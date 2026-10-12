"""Filename parsing and path helpers for the Bainbridge drawing datasets."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
KNOWN_CONDITIONS = {"delayed", "immediate", "copy", "schema"}

_PATTERNS = {
    "delayed": re.compile(
        r"^(?P<participant>\d+)_(?P<order>\d+)_(?P<memory>high|low)_"
        r"(?P<scene>[a-z0-9_]+)$",
        re.IGNORECASE,
    ),
    "immediate": re.compile(
        r"^w(?P<participant>\d+)_(?P<order>\d+)_(?P<memory>high|low)_"
        r"(?P<scene>[a-z0-9_]+)$",
        re.IGNORECASE,
    ),
    "copy": re.compile(
        r"^c(?P<participant>\d+)_(?P<order>\d+)_(?P<memory>high|low)_"
        r"(?P<scene>[a-z0-9_]+)$",
        re.IGNORECASE,
    ),
    "schema": re.compile(
        r"^c(?P<participant>\d+)_(?P<order>\d+)_(?P<scene>[a-z0-9_]+)$",
        re.IGNORECASE,
    ),
}


@dataclass(frozen=True)
class DrawingIdentity:
    """Identifiers explicitly recoverable from a documented filename."""

    participant_id: str
    order: int
    memory: str | None
    scene_category: str


def normalize_category(value: str) -> str:
    """Normalize category spelling only for exact index matching."""

    return re.sub(r"[^a-z0-9]", "", value.lower())


def iter_files(root: Path, suffixes: set[str]) -> list[Path]:
    """Return deterministic, hidden-file-free recursive file paths."""

    if not root.exists():
        return []
    return sorted(
        (
            path
            for path in root.rglob("*")
            if path.is_file()
            and path.suffix.lower() in suffixes
            and not any(part.startswith(".") for part in path.relative_to(root).parts)
        ),
        key=lambda path: path.as_posix().lower(),
    )


def parse_drawing_name(path: Path, condition: str) -> DrawingIdentity | None:
    """Parse only the filename forms documented by the dataset provider."""

    pattern = _PATTERNS.get(condition)
    if pattern is None:
        return None
    match = pattern.fullmatch(path.stem)
    if match is None:
        return None
    groups = match.groupdict()
    participant_code = groups["participant"]
    prefix = {"delayed": "", "immediate": "w", "copy": "c", "schema": "c"}[condition]
    return DrawingIdentity(
        participant_id=f"{condition}:{prefix}{participant_code}",
        order=int(groups["order"]),
        memory=groups.get("memory", None).lower() if groups.get("memory") else None,
        scene_category=groups["scene"],
    )


def relative_path(path: Path, project_root: Path) -> str:
    """Return a stable POSIX path relative to the repository root."""

    return path.resolve().relative_to(project_root.resolve()).as_posix()
