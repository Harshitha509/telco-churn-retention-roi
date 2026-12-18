"""Copy what the dashboard needs into app/data, so it runs without the pipeline."""

import json
from pathlib import Path


def export_dashboard_data(results_path: Path, config: dict, app_data: Path) -> None:
    """Save the results and the assumptions behind them in one small file.

    The scored test customers are saved next to it by the model step.
    """
    data = {
        "results": json.loads(results_path.read_text(encoding="utf-8")),
        "offer": config["retention_offer"],
        "experiment": config["experiment"],
    }
    app_data.mkdir(parents=True, exist_ok=True)
    path = app_data / "dashboard.json"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
