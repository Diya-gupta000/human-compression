"""Structured validation for the drawing manifest and local raw files."""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass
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
    KNOWN_CONDITIONS,
    iter_files,
    parse_drawing_name,
    relative_path,
)


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    message: str
    record_id: str = ""
    path: str = ""


@dataclass
class ValidationReport:
    issues: list[Issue]
    metrics: dict[str, Any]

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": self.metrics,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "issues": [asdict(issue) for issue in self.issues],
        }


def _as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def _resolve_manifest_path(value: str, project_root: Path) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else project_root / path


def _validate_image(path: Path, role: str, record_id: str) -> list[Issue]:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            width, height = image.size
        if width <= 0 or height <= 0:
            return [
                Issue(
                    "invalid_image_dimensions",
                    "error",
                    f"{role} image has invalid dimensions {width}x{height}",
                    record_id,
                    path.as_posix(),
                )
            ]
    except (OSError, UnidentifiedImageError, ValueError) as exc:
        return [
            Issue(
                "unreadable_image",
                "error",
                f"{role} image is unreadable: {exc}",
                record_id,
                path.as_posix(),
            )
        ]
    return []


def _duplicates(values: Iterable[str]) -> set[str]:
    counts = Counter(value for value in values if value)
    return {value for value, count in counts.items() if count > 1}


def validate_rows(
    rows: list[dict[str, Any]],
    *,
    project_root: Path,
    condition_dirs: dict[str, Path],
    originals_dir: Path,
    annotations_dir: Path,
) -> ValidationReport:
    issues: list[Issue] = []
    if not rows:
        issues.append(
            Issue("empty_manifest", "error", "manifest contains no drawing rows")
        )

    duplicate_ids = _duplicates(str(row.get("record_id", "")) for row in rows)
    for value in sorted(duplicate_ids):
        issues.append(
            Issue(
                "duplicate_record_id", "error", f"duplicate record_id: {value}", value
            )
        )

    duplicate_drawings = _duplicates(str(row.get("drawing_path", "")) for row in rows)
    for value in sorted(duplicate_drawings):
        issues.append(
            Issue(
                "duplicate_file_mapping",
                "error",
                f"drawing mapped more than once: {value}",
                path=value,
            )
        )

    complete_mappings = _duplicates(
        "|".join(
            str(row.get(column, ""))
            for column in ("condition", "participant_id", "scene_id", "drawing_path")
        )
        for row in rows
    )
    for value in sorted(complete_mappings):
        issues.append(
            Issue(
                "duplicate_file_mapping",
                "error",
                f"duplicate reconstruction mapping: {value}",
            )
        )

    represented: set[str] = set()
    checked_images: set[Path] = set()
    missing_counts: Counter[str] = Counter()
    corrupt_count = 0

    for row in rows:
        record_id = str(row.get("record_id", ""))
        condition = str(row.get("condition", ""))
        for required in (
            "record_id",
            "scene_id",
            "participant_id",
            "condition",
            "drawing_path",
        ):
            if not str(row.get(required, "")).strip():
                issues.append(
                    Issue(
                        "missing_required_identifier",
                        "error",
                        f"missing required field: {required}",
                        record_id,
                    )
                )

        if condition not in KNOWN_CONDITIONS:
            issues.append(
                Issue(
                    "unknown_condition",
                    "error",
                    f"unknown condition: {condition}",
                    record_id,
                )
            )

        drawing_value = str(row.get("drawing_path", ""))
        drawing_path = _resolve_manifest_path(drawing_value, project_root)
        if drawing_value:
            represented.add(Path(drawing_value).as_posix())
        if (
            drawing_path is not None
            and condition in KNOWN_CONDITIONS
            and parse_drawing_name(drawing_path, condition) is None
        ):
            competing = sorted(
                other
                for other in KNOWN_CONDITIONS - {condition}
                if parse_drawing_name(drawing_path, other) is not None
            )
            if competing:
                issues.append(
                    Issue(
                        "condition_filename_conflict",
                        "error",
                        "filename matches a different condition grammar: "
                        + ", ".join(competing),
                        record_id,
                        drawing_value,
                    )
                )
            else:
                issues.append(
                    Issue(
                        "inconsistent_filename_pattern",
                        "warning",
                        "drawing filename does not match documented condition pattern",
                        record_id,
                        drawing_value,
                    )
                )
        if drawing_path is None or not drawing_path.is_file():
            missing_counts["drawing"] += 1
            issues.append(
                Issue(
                    "missing_drawing",
                    "error",
                    "drawing file does not exist",
                    record_id,
                    drawing_value,
                )
            )
        else:
            if drawing_path not in checked_images:
                image_issues = _validate_image(drawing_path, "drawing", record_id)
                issues.extend(image_issues)
                corrupt_count += sum(
                    issue.code == "unreadable_image" for issue in image_issues
                )
                checked_images.add(drawing_path)

        source_value = str(row.get("source_image_path", ""))
        source_path = _resolve_manifest_path(source_value, project_root)
        if source_value:
            represented.add(Path(source_value).as_posix())
        source_required = condition in {"delayed", "immediate", "copy"}
        if source_required and (source_path is None or not source_path.is_file()):
            missing_counts["source"] += 1
            issues.append(
                Issue(
                    "missing_source_image",
                    "error",
                    "source image does not exist or is not uniquely mapped",
                    record_id,
                    source_value,
                )
            )
        elif (
            source_path is not None
            and source_path.is_file()
            and source_path not in checked_images
        ):
            image_issues = _validate_image(source_path, "source", record_id)
            issues.extend(image_issues)
            corrupt_count += sum(
                issue.code == "unreadable_image" for issue in image_issues
            )
            checked_images.add(source_path)

        annotation_value = str(row.get("annotation_path", ""))
        annotation_path = _resolve_manifest_path(annotation_value, project_root)
        if annotation_value:
            represented.add(Path(annotation_value).as_posix())
        if source_required and (
            annotation_path is None or not annotation_path.is_file()
        ):
            missing_counts["annotation"] += 1
            issues.append(
                Issue(
                    "missing_annotation",
                    "warning",
                    "annotation does not exist or is not uniquely mapped",
                    record_id,
                    annotation_value,
                )
            )

        for exists_column, path_column, path_obj in (
            ("source_exists", "source_image_path", source_path),
            ("drawing_exists", "drawing_path", drawing_path),
            ("annotation_exists", "annotation_path", annotation_path),
        ):
            recorded = _as_bool(row.get(exists_column, False))
            observed = bool(path_obj and path_obj.is_file())
            if recorded != observed:
                issues.append(
                    Issue(
                        "stale_exists_flag",
                        "warning",
                        f"{exists_column}={recorded} but observed {observed}",
                        record_id,
                        str(row.get(path_column, "")),
                    )
                )

    raw_files: list[Path] = []
    for directory in condition_dirs.values():
        raw_files.extend(iter_files(directory, IMAGE_SUFFIXES))
    raw_files.extend(iter_files(originals_dir, IMAGE_SUFFIXES))
    raw_files.extend(iter_files(annotations_dir, {".xml"}))
    orphan_paths: list[str] = []
    for path in sorted(set(raw_files), key=lambda item: item.as_posix().lower()):
        relative = relative_path(path, project_root)
        if relative not in represented:
            orphan_paths.append(relative)
            issues.append(
                Issue(
                    "orphan_file",
                    "warning",
                    "raw file is not represented in the manifest",
                    path=relative,
                )
            )

    issue_counts = Counter(issue.code for issue in issues)
    metrics = {
        "manifest_rows": len(rows),
        "duplicate_record_ids": len(duplicate_ids),
        "duplicate_drawing_paths": len(duplicate_drawings),
        "missing_source_images": missing_counts["source"],
        "missing_drawings": missing_counts["drawing"],
        "missing_annotations": missing_counts["annotation"],
        "corrupt_or_unreadable_images": corrupt_count,
        "unknown_conditions": issue_counts["unknown_condition"],
        "ambiguous_or_inconsistent_identifiers": (
            issue_counts["inconsistent_filename_pattern"]
            + issue_counts["condition_filename_conflict"]
            + issue_counts["missing_required_identifier"]
        ),
        "orphan_files": len(orphan_paths),
    }
    return ValidationReport(issues=issues, metrics=metrics)


def validate_manifest(
    manifest_path: Path = MANIFEST_PATH,
    *,
    project_root: Path = PROJECT_ROOT,
    condition_dirs: dict[str, Path] | None = None,
    originals_dir: Path | None = None,
    annotations_dir: Path | None = None,
) -> ValidationReport:
    with manifest_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return validate_rows(
        rows,
        project_root=project_root,
        condition_dirs=condition_dirs or CONDITION_DIRS,
        originals_dir=originals_dir or ORIGINALS_DIR,
        annotations_dir=annotations_dir or ANNOTATIONS_DIR,
    )
