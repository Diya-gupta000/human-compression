"""Project paths and dataset constants."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.environ.get("HUMAN_COMPRESSION_DATA_ROOT", PROJECT_ROOT / "data"))
RAW_ROOT = DATA_ROOT / "raw"
MANIFEST_PATH = DATA_ROOT / "manifests" / "data_manifest.csv"
AUDIT_JSON_PATH = DATA_ROOT / "manifests" / "data_audit.json"
AUDIT_MARKDOWN_PATH = PROJECT_ROOT / "docs" / "DATA_AUDIT.md"

CONDITIONS = ("delayed", "immediate", "copy", "schema")
CONDITION_DIRS = {condition: RAW_ROOT / condition for condition in CONDITIONS}
ORIGINALS_DIR = RAW_ROOT / "originals"
ANNOTATIONS_DIR = RAW_ROOT / "annotations"
