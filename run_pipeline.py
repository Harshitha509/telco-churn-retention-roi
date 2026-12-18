"""Run the whole project from raw CSV to results with one command.

Built so far: ingest -> dbt -> data summary. Later steps are added as they are built.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from src.data_summary import summarize_data
from src.ingest import load_raw_csv
from src.utils import ROOT, load_config, save_results


def run_dbt(warehouse_path: Path) -> None:
    """Build and test every dbt model. Stops the pipeline if anything fails."""
    dbt_dir = str(ROOT / "dbt_project")
    dbt = shutil.which("dbt", path=str(Path(sys.executable).parent))
    if dbt is None:
        raise RuntimeError("dbt not found next to this Python. Use the project's .venv.")
    command = [dbt, "build"]
    command += ["--project-dir", dbt_dir, "--profiles-dir", dbt_dir]
    env = {**os.environ, "TELCO_WAREHOUSE": str(warehouse_path)}
    subprocess.run(command, check=True, env=env, cwd=ROOT)


def main() -> None:
    config = load_config()
    paths = config["paths"]

    rows = load_raw_csv(paths["raw_csv"], paths["warehouse"])
    print(f"Loaded {rows:,} raw rows", flush=True)

    run_dbt(paths["warehouse"])

    summary = summarize_data(paths["warehouse"])
    save_results("data", summary, paths["results"])
    print(f"Data summary: {summary}")


if __name__ == "__main__":
    main()
