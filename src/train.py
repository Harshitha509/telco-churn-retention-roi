"""Train the churn model and check that its probabilities can be trusted.

The targeting step multiplies the predicted probability by money, so a "60% risk"
has to mean that about 60 in 100 such customers churn. Every choice (features, model,
recalibration) is made with cross-validation on the training set. The test set is
only used for the final report.
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_val_predict,
    train_test_split,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from statsmodels.stats.proportion import proportion_confint

CATEGORIES = ["internet_service", "contract", "payment_method"]
FLAGS = [
    "is_senior_citizen", "has_partner", "has_dependents", "has_phone_service",
    "has_multiple_lines", "has_online_security", "has_online_backup",
    "has_device_protection", "has_tech_support", "has_streaming_tv",
    "has_streaming_movies", "has_paperless_billing",
]
# Left out on purpose:
# - gender: adds nothing in cross-validation, and offers should not depend on it
# - total_charges: close to tenure x monthly charges
# - estimated_customer_value: monthly charges times an assumption
# - tenure_bucket, add_on_count and similar: summaries of columns already used
FEATURES = CATEGORIES + FLAGS + ["tenure_months", "monthly_charges"]

BOOSTING_GRID = {
    "histgradientboostingclassifier__learning_rate": [0.03, 0.06, 0.1],
    "histgradientboostingclassifier__max_iter": [50, 100, 200],
    "histgradientboostingclassifier__max_leaf_nodes": [4, 8, 15],
    "histgradientboostingclassifier__l2_regularization": [0, 5],
}


# --- models ------------------------------------------------------------------


def logistic_model(log_tenure: bool = True):
    """Logistic regression. Log tenure lets risk fall fast early on, then level off."""
    scaled_tenure = StandardScaler()
    if log_tenure:
        scaled_tenure = make_pipeline(FunctionTransformer(np.log1p), StandardScaler())
    columns = make_column_transformer(
        (OneHotEncoder(drop="first"), CATEGORIES),
        (scaled_tenure, ["tenure_months"]),
        (StandardScaler(), ["monthly_charges"]),
        ("passthrough", FLAGS),
    )
    return make_pipeline(columns, LogisticRegression(max_iter=2000))


def boosting_model(seed: int):
    """Gradient boosting on the same features."""
    columns = make_column_transformer(
        (OneHotEncoder(drop="first"), CATEGORIES), remainder="passthrough"
    )
    return make_pipeline(columns, HistGradientBoostingClassifier(random_state=seed))


# --- metrics -----------------------------------------------------------------


def top_fraction_metrics(churned: np.ndarray, risk: np.ndarray, fraction: float) -> dict:
    """Precision, recall and lift if we contact the riskiest `fraction` of customers."""
    contacted = round(len(churned) * fraction)
    riskiest_first = np.argsort(-risk, kind="stable")
    caught = int(churned[riskiest_first][:contacted].sum())
    precision = caught / contacted
    low, high = proportion_confint(caught, contacted, method="wilson")
    return {
        "fraction": fraction,
        "customers": contacted,
        "churners_caught": caught,
        "precision": round(precision, 6),
        "precision_ci_low": round(float(low), 6),
        "precision_ci_high": round(float(high), 6),
        "recall": round(caught / int(churned.sum()), 6),
        "lift": round(precision / float(churned.mean()), 6),
    }


def calibration_by(churned: np.ndarray, risk: np.ndarray, groups) -> list[dict]:
    """Average predicted risk against the actual churn rate in each group."""
    frame = pd.DataFrame({"churned": churned, "risk": risk, "group": np.asarray(groups)})
    return [
        {
            "group": str(group),
            "customers": len(rows),
            "predicted": round(float(rows["risk"].mean()), 6),
            "actual": round(float(rows["churned"].mean()), 6),
        }
        for group, rows in frame.groupby("group")
    ]


def risk_deciles(risk: np.ndarray) -> np.ndarray:
    """Ten equal-sized groups, 1 = lowest predicted risk."""
    return pd.qcut(risk, 10, labels=False) + 1


def calibration_line(churned: np.ndarray, risk: np.ndarray) -> tuple[float, float]:
    """Intercept and slope of actual on predicted log-odds. Perfect is 0 and 1."""
    # isotonic recalibration can return exactly 0 or 1, which have no log-odds
    risk = np.clip(risk, 0.001, 0.999)
    log_odds = np.log(risk / (1 - risk))
    fit = sm.Logit(churned, sm.add_constant(log_odds)).fit(disp=0)
    return float(fit.params[0]), float(fit.params[1])


def score_model(churned: np.ndarray, risk: np.ndarray, fractions: list[float]) -> dict:
    """Ranking quality, probability quality and top-X% results for one set of predictions."""
    intercept, slope = calibration_line(churned, risk)
    deciles = calibration_by(churned, risk, risk_deciles(risk))
    gap = sum(abs(d["predicted"] - d["actual"]) * d["customers"] for d in deciles) / len(risk)
    return {
        "roc_auc": round(float(roc_auc_score(churned, risk)), 6),
        "pr_auc": round(float(average_precision_score(churned, risk)), 6),
        "log_loss": round(float(log_loss(churned, risk)), 6),
        "brier": round(float(brier_score_loss(churned, risk)), 6),
        "calibration_gap": round(gap, 6),
        "calibration_intercept": round(intercept, 6),
        "calibration_slope": round(slope, 6),
        "top": [top_fraction_metrics(churned, risk, f) for f in fractions],
    }


# --- training ----------------------------------------------------------------


def tenure_groups(customers: pd.DataFrame) -> pd.Series:
    """Finer early-tenure groups than the mart, because risk changes fastest there."""
    edges = [-1, 1, 3, 6, 12, 24, 48, np.inf]
    labels = ["00-01", "02-03", "04-06", "07-12", "13-24", "25-48", "49+"]
    return pd.cut(customers["tenure_months"], edges, labels=labels).astype(str)


def choose_model(cv_scores: dict, min_gain: float) -> str:
    """Keep logistic regression unless boosting clearly ranks customers better."""
    gain = cv_scores["gradient_boosting"]["pr_auc"] - cv_scores["logistic_regression"]["pr_auc"]
    return "gradient_boosting" if gain >= min_gain else "logistic_regression"


def choose_calibration(cv_scores: dict, min_gain: float) -> str:
    """Keep the raw probabilities unless recalibration clearly lowers log loss."""
    best = min(cv_scores, key=lambda name: cv_scores[name]["log_loss"])
    gain = cv_scores["none"]["log_loss"] - cv_scores[best]["log_loss"]
    return best if gain >= min_gain else "none"


def importance(model, customers: pd.DataFrame, seed: int) -> list[dict]:
    """Drop in PR-AUC when one column is shuffled. Bigger drop = more important."""
    shuffled = permutation_importance(
        model, customers[FEATURES], customers["churned"].astype(int),
        scoring="average_precision", n_repeats=30, random_state=seed,
    )
    rows = [
        {"feature": name, "pr_auc_drop": round(float(drop), 6), "std": round(float(std), 6)}
        for name, drop, std in zip(FEATURES, shuffled.importances_mean, shuffled.importances_std)
    ]
    return sorted(rows, key=lambda row: -row["pr_auc_drop"])


def train_churn_model(customers: pd.DataFrame, settings: dict):
    """Choose, fit and test the model.

    Returns the fitted model, the scored test customers and every number to report.
    """
    seed, fractions = settings["random_seed"], settings["top_fractions"]
    train, test = train_test_split(
        customers, test_size=settings["test_size"], stratify=customers["churned"], random_state=seed
    )
    train_y, test_y = (part["churned"].astype(int).to_numpy() for part in (train, test))
    folds = StratifiedKFold(settings["cv_folds"], shuffle=True, random_state=seed)

    def cv_risk(model) -> np.ndarray:
        """Risk for each training customer, from a model that did not see them."""
        return cross_val_predict(
            model, train[FEATURES], train_y, cv=folds, method="predict_proba"
        )[:, 1]

    # 1. choose the model
    search = GridSearchCV(
        boosting_model(seed), BOOSTING_GRID, scoring="neg_log_loss", cv=folds, n_jobs=-1
    ).fit(train[FEATURES], train_y)
    candidates = {
        "logistic_linear_tenure": logistic_model(log_tenure=False),
        "logistic_regression": logistic_model(),
        "gradient_boosting": search.best_estimator_,
    }
    cv_risks = {name: cv_risk(model) for name, model in candidates.items()}
    cv_scores = {name: score_model(train_y, risk, fractions) for name, risk in cv_risks.items()}
    chosen = choose_model(cv_scores, settings["min_pr_auc_gain"])

    # 2. decide whether its probabilities need recalibrating
    options = {"none": candidates[chosen]}
    for method in ("sigmoid", "isotonic"):
        options[method] = CalibratedClassifierCV(candidates[chosen], method=method, cv=folds)
    calibration_scores = {
        name: score_model(train_y, cv_risk(model), fractions) for name, model in options.items()
    }
    calibration = choose_calibration(calibration_scores, settings["min_log_loss_gain"])

    # 3. fit on the training set, then look at the test set
    model = options[calibration].fit(train[FEATURES], train_y)
    risk = model.predict_proba(test[FEATURES])[:, 1]
    boosting_risk = search.best_estimator_.predict_proba(test[FEATURES])[:, 1]

    results = {
        "train_customers": len(train),
        "test_customers": len(test),
        "test_churn_rate": round(float(test_y.mean()), 6),
        "chosen_model": chosen,
        "chosen_calibration": calibration,
        "boosting_settings": {k.split("__")[1]: v for k, v in search.best_params_.items()},
        "cross_validation": cv_scores,
        "cross_validation_calibration": calibration_scores,
        "cv_calibration_by_tenure": {
            name: calibration_by(train_y, cv_risks[name], tenure_groups(train)) for name in candidates
        },
        "test": score_model(test_y, risk, fractions),
        "test_gradient_boosting": score_model(test_y, boosting_risk, fractions),
        "test_calibration_by_decile": calibration_by(test_y, risk, risk_deciles(risk)),
        "test_calibration_by_tenure": calibration_by(test_y, risk, tenure_groups(test)),
        "test_calibration_by_contract": calibration_by(test_y, risk, test["contract"]),
        "importance": importance(model, test, seed),
    }
    scored = test[["customer_id"] + FEATURES + ["churned"]].assign(churn_probability=risk)
    return model, scored.sort_values("churn_probability", ascending=False), results


def save_model(model, scored: pd.DataFrame, app_data: Path) -> None:
    """Save the fitted model and the scored test customers for later steps and the app."""
    app_data.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, app_data / "churn_model.joblib")
    scored.to_parquet(app_data / "scored_test_customers.parquet", index=False)
