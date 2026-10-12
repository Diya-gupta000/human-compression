"""Build a deterministic, one-row-per-drawing dataset manifest."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

from human_compression.config import (
    ANNOTATIONS_DIR,
    CONDITION_DIRS,
    MANIFEST_PATH,
    ORIGINALS_DIR,
    PROJECT_ROOT,
)
from human_compression.data.paths import (
    IMAGE_SUFFIXES,
    iter_files,
    normalize_category,
    parse_drawing_name,
    relative_path,
)

MANIFEST_COLUMNS = [
    "record_id",
    "scene_id",
    "participant_id",
    "condition",
    "source_image_path",
    "drawing_path",
    "annotation_path",
    "source_width",
    "source_height",
    "drawing_width",
    "drawing_height",
    "source_exists",
    "drawing_exists",
    "annotation_exists",
    "notes",
]


def _dimensions(path: Path | None) -> tuple[int | str, int | str]:
    if path is None or not path.is_file():
        return "", ""
    try:
        with Image.open(path) as image:
            return image.size
    except (OSError, UnidentifiedImageError):
        return "", ""


def _source_index(originals_dir: Path) -> dict[tuple[str, str], list[Path]]:
    index: dict[tuple[str, str], list[Path]] = {}
    for path in iter_files(originals_dir, IMAGE_SUFFIXES):
        stem = path.stem.lower()
        memory = next(
            (
                value
                for value in ("high", "low", "foil")
                if stem.startswith(f"{value}_")
            ),
            None,
        )
        if memory is None:
            continue
        relative_parts = path.relative_to(originals_dir).parts
        category = relative_parts[0] if len(relative_parts) > 1 else ""
        key = (memory, normalize_category(category))
        index.setdefault(key, []).append(path)
    return index


def _annotation_index(annotations_dir: Path) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    for path in iter_files(annotations_dir, {".xml"}):
        index.setdefault(path.stem.lower(), []).append(path)
    return index


def _expected_drawings(directory: Path) -> list[Path]:
    """Combine local images with filenames declared by saved Dataverse metadata."""

    paths = set(iter_files(directory, IMAGE_SUFFIXES))
    metadata_path = directory / "dataverse-metadata.json"
    if not metadata_path.is_file():
        return sorted(paths, key=lambda path: path.as_posix().lower())
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        for item in metadata["data"]["latestVersion"]["files"]:
            relative = Path(item.get("directoryLabel") or "") / item["label"]
            paths.add(directory / relative)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        # Validation reports only local images if metadata is malformed. The raw
        # metadata remains untouched for direct inspection.
        pass
    return sorted(paths, key=lambda path: path.as_posix().lower())


def build_manifest(
    *,
    project_root: Path = PROJECT_ROOT,
    condition_dirs: dict[str, Path] | None = None,
    originals_dir: Path | None = None,
    annotations_dir: Path | None = None,
    output_path: Path | None = MANIFEST_PATH,
) -> list[dict[str, Any]]:
    """Build and optionally write the canonical manifest.

    Ambiguous or undocumented filenames remain represented, with identifiers
    left empty and an explicit note. No identifiers are guessed.
    """

    condition_dirs = condition_dirs or CONDITION_DIRS
    originals_dir = originals_dir or ORIGINALS_DIR
    annotations_dir = annotations_dir or ANNOTATIONS_DIR
    sources = _source_index(originals_dir)
    annotations = _annotation_index(annotations_dir)
    rows: list[dict[str, Any]] = []

    for condition in sorted(condition_dirs):
        for drawing in _expected_drawings(condition_dirs[condition]):
            identity = parse_drawing_name(drawing, condition)
            notes: list[str] = []
            source: Path | None = None
            annotation: Path | None = None
            participant_id = ""
            scene_id = ""

            if identity is None:
                notes.append("filename does not match the documented condition pattern")
                if condition == "delayed":
                    partial = re.fullmatch(
                        r"(?P<participant>\d+)_(?P<order>\d+)_(?:x{3,4}|\?{3})",
                        drawing.stem,
                        re.IGNORECASE,
                    )
                    if partial:
                        participant_id = f"delayed:{partial.group('participant')}"
                        notes.append(
                            "provider placeholder preserves participant/order but not "
                            "source identity"
                        )
            else:
                participant_id = identity.participant_id
                category_key = normalize_category(identity.scene_category)
                if condition == "schema":
                    scene_id = f"category:{category_key}"
                    notes.append("category-name drawing; no source image by design")
                else:
                    matches = sources.get((identity.memory or "", category_key), [])
                    if len(matches) == 1:
                        source = matches[0]
                        scene_id = source.stem
                        annotation_matches = annotations.get(source.stem.lower(), [])
                        if len(annotation_matches) == 1:
                            annotation = annotation_matches[0]
                        elif len(annotation_matches) > 1:
                            notes.append("multiple annotation files match source stem")
                    elif not matches:
                        notes.append(
                            "no source image matches documented memory/category fields"
                        )
                    else:
                        notes.append(
                            "multiple source images match documented "
                            "memory/category fields"
                        )

            source_width, source_height = _dimensions(source)
            drawing_width, drawing_height = _dimensions(drawing)
            source_path = relative_path(source, project_root) if source else ""
            annotation_path = (
                relative_path(annotation, project_root) if annotation else ""
            )
            rows.append(
                {
                    "record_id": f"{condition}:{drawing.stem}",
                    "scene_id": scene_id,
                    "participant_id": participant_id,
                    "condition": condition,
                    "source_image_path": source_path,
                    "drawing_path": relative_path(drawing, project_root),
                    "annotation_path": annotation_path,
                    "source_width": source_width,
                    "source_height": source_height,
                    "drawing_width": drawing_width,
                    "drawing_height": drawing_height,
                    "source_exists": bool(source and source.is_file()),
                    "drawing_exists": drawing.is_file(),
                    "annotation_exists": bool(annotation and annotation.is_file()),
                    "notes": "; ".join(notes),
                }
            )

    rows.sort(key=lambda row: (str(row["condition"]), str(row["drawing_path"])))
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    return rows
