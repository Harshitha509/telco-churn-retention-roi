"""Run the whole project from raw CSV to results with one command.

ingest -> dbt -> data summary -> churn drivers -> model -> targeting -> experiment
-> dashboard data
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from src.data_summary import summarize_data
from src.drivers import load_features, save_driver_charts, summarize_drivers
from src.experiment import design_experiment
from src.experiment_charts import sample_size_chart
from src.export import export_dashboard_data
from src.ingest import load_raw_csv
from src.model_charts import save_model_charts
from src.targeting import analyze_targeting, profit_curve
from src.targeting_charts import profit_curve_chart
from src.train import save_model, train_churn_model
from src.utils import ROOT, load_config, save_results


def run_dbt(warehouse_path: Path, offer: dict) -> None:
    """Build and test every dbt model. Stops the pipeline if anything fails.

    The customer value assumptions are passed in from config.yaml, so they are not
    repeated in the dbt project.
    """
    dbt_dir = str(ROOT / "dbt_project")
    dbt = shutil.which("dbt", path=str(Path(sys.executable).parent))
    if dbt is None:
        raise RuntimeError("dbt not found next to this Python. Use the project's .venv.")
    command = [dbt, "build"]
    command += ["--project-dir", dbt_dir, "--profiles-dir", dbt_dir]
    dbt_vars = {name: offer[name] for name in ("months_of_value", "gross_margin")}
    command += ["--vars", json.dumps(dbt_vars)]
    env = {**os.environ, "TELCO_WAREHOUSE": str(warehouse_path)}
    subprocess.run(command, check=True, env=env, cwd=ROOT)


def main() -> None:
    config = load_config()
    paths = config["paths"]

    rows = load_raw_csv(paths["raw_csv"], paths["warehouse"])
    print(f"Loaded {rows:,} raw rows", flush=True)

    run_dbt(paths["warehouse"], config["retention_offer"])

    summary = summarize_data(paths["warehouse"])
    save_results("data", summary, paths["results"])
    print(f"Data summary: {summary}")

    customers = load_features(paths["warehouse"])
    drivers = summarize_drivers(customers)
    save_results("drivers", drivers, paths["results"])
    save_driver_charts(drivers, paths["figures"])
    print(f"Churn driver charts saved to {paths['figures']}")

    model, scored, model_results = train_churn_model(customers, config["model"])
    save_model(model, scored, paths["app_data"])
    save_results("model", model_results, paths["results"])
    save_model_charts(scored, model_results, paths["figures"])
    print(f"Model: {model_results['chosen_model']}, recalibration: {model_results['chosen_calibration']}")

    offer = config["retention_offer"]
    targeting = analyze_targeting(
        scored, offer, config["sensitivity"], config["model"]["random_seed"]
    )
    save_results("targeting", targeting, paths["results"])
    profit_curve_chart(
        profit_curve(scored, offer), targeting, paths["figures"] / "profit_curve.png"
    )
    plan = targeting["plans"]["expected_profit_above_zero"]
    print(
        f"Targeting (PROJECTED): contact {plan['targeted_share']:.1%}, "
        f"net ${plan['expected_net_test_set']:,.0f} on the test set"
    )

    experiment = design_experiment(
        scored, summary["customers"], config, targeting["break_even_save_rate"]["backtest"]
    )
    save_results("experiment", experiment, paths["results"])
    sample_size_chart(experiment, paths["figures"] / "experiment_sample_size.png")
    print(f"SIMULATED test decision: {experiment['simulated_test']['decision']}")

    export_dashboard_data(paths["results"], config, paths["app_data"])
    print("Dashboard data exported")


if __name__ == "__main__":
    main()
