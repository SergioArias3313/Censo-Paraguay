"""Pipeline Censo Paraguay 2022 a nivel manzano (Ciudata, DA-330)."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUTPUT = ROOT / "data" / "output"
LOGS = ROOT / "logs"


def load_config() -> dict:
    with open(ROOT / "config" / "sources.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
