"""Tests for the model metrics and selection rules."""

import numpy as np
import pytest

from src.train import (
    FEATURES, calibration_by, calibration_line, choose_calibration, choose_model,
    top_fraction_metrics,
)


def test_top_fraction_metrics_on_hand_checked_case():
    churned = np.array([0, 1, 0, 1, 0, 0, 0, 0, 1, 1])
    risk = np.array([0.1, 0.9, 0.2, 0.8, 0.3, 0.1, 0.1, 0.1, 0.4, 0.05])

    top = top_fraction_metrics(churned, risk, 0.2)

    assert top["customers"] == 2
    assert top["precision"] == 1.0
    assert top["recall"] == 0.5
    assert top["lift"] == 2.5


def test_calibration_by_compares_predicted_with_actual():
    rows = calibration_by(np.array([1, 0, 1, 1]), np.array([0.4, 0.6, 0.9, 0.7]), ["a", "a", "b", "b"])
    assert rows[0] == {"group": "a", "customers": 2, "predicted": 0.5, "actual": 0.5}
    assert rows[1] == {"group": "b", "customers": 2, "predicted": 0.8, "actual": 1.0}


def test_calibration_line_is_near_0_and_1_for_honest_probabilities():
    rng = np.random.default_rng(0)
    risk = rng.uniform(0.05, 0.95, 50_000)
    churned = (rng.random(50_000) < risk).astype(int)
    intercept, slope = calibration_line(churned, risk)
    assert intercept == pytest.approx(0, abs=0.05)
    assert slope == pytest.approx(1, abs=0.05)


def test_simpler_model_is_kept_when_the_gain_is_small():
    scores = {"logistic_regression": {"pr_auc": 0.65}, "gradient_boosting": {"pr_auc": 0.655}}
    assert choose_model(scores, min_gain=0.01) == "logistic_regression"
    scores["gradient_boosting"]["pr_auc"] = 0.70
    assert choose_model(scores, min_gain=0.01) == "gradient_boosting"


def test_recalibration_is_only_used_when_it_helps():
    scores = {"none": {"log_loss": 0.41}, "sigmoid": {"log_loss": 0.4099}, "isotonic": {"log_loss": 0.43}}
    assert choose_calibration(scores, min_gain=0.001) == "none"
    scores["sigmoid"]["log_loss"] = 0.40
    assert choose_calibration(scores, min_gain=0.001) == "sigmoid"


def test_outcome_and_assumption_columns_are_not_features():
    assert not {"churned", "customer_id", "estimated_customer_value"} & set(FEATURES)
