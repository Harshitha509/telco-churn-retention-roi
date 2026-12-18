"""Run the whole project from raw CSV to results with one command.

Built so far: ingest -> dbt -> data summary -> churn drivers. Later steps are added as they are built.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from src.data_summary import summarize_data
from src.drivers import load_features, save_driver_charts, summarize_drivers
from src.ingest import load_raw_csv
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


if __name__ == "__main__":
    main()
