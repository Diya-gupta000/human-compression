from __future__ import annotations

from pathlib import Path

from PIL import Image

from human_compression.data.validate_dataset import validate_rows


def _image(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), color="white").save(path)


def _row(path: str, **updates: object) -> dict[str, object]:
    row: dict[str, object] = {
        "record_id": "schema:c1_1_bedroom",
        "scene_id": "category:bedroom",
        "participant_id": "schema:c1",
        "condition": "schema",
        "source_image_path": "",
        "drawing_path": path,
        "annotation_path": "",
        "source_exists": False,
        "drawing_exists": True,
        "annotation_exists": False,
    }
    row.update(updates)
    return row


def _validate(tmp_path: Path, rows: list[dict[str, object]]):
    return validate_rows(
        rows,
        project_root=tmp_path,
        condition_dirs={"schema": tmp_path / "data/raw/schema"},
        originals_dir=tmp_path / "data/raw/originals",
        annotations_dir=tmp_path / "data/raw/annotations",
    )


def test_duplicate_detection(tmp_path: Path) -> None:
    path = "data/raw/schema/c1_1_bedroom.jpg"
    _image(tmp_path / path)
    report = _validate(tmp_path, [_row(path), _row(path)])
    assert {issue.code for issue in report.errors} >= {
        "duplicate_record_id",
        "duplicate_file_mapping",
    }


def test_missing_file_detection(tmp_path: Path) -> None:
    report = _validate(tmp_path, [_row("data/raw/schema/c1_1_bedroom.jpg")])
    assert "missing_drawing" in {issue.code for issue in report.errors}


def test_corrupt_image_detection(tmp_path: Path) -> None:
    path = tmp_path / "data/raw/schema/c1_1_bedroom.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not an image")
    report = _validate(tmp_path, [_row("data/raw/schema/c1_1_bedroom.jpg")])
    assert "unreadable_image" in {issue.code for issue in report.errors}


def test_unknown_condition_detection(tmp_path: Path) -> None:
    path = "data/raw/schema/c1_1_bedroom.jpg"
    _image(tmp_path / path)
    report = _validate(tmp_path, [_row(path, condition="mystery")])
    assert "unknown_condition" in {issue.code for issue in report.errors}
