"""Small helpers shared by every pipeline step."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    """Read config.yaml and turn every entry under `paths` into an absolute path."""
    config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    config["paths"] = {name: ROOT / path for name, path in config["paths"].items()}
    return config


def save_results(section: str, values: dict, results_path: Path) -> None:
    """Replace one section of results.json and leave the other sections alone."""
    results = {}
    if results_path.exists():
        results = json.loads(results_path.read_text(encoding="utf-8"))
    results[section] = values
    results_path.parent.mkdir(parents=True, exist_ok=True)
    results_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
