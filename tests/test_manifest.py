from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from human_compression.data.build_manifest import build_manifest


def _image(path: Path, size: tuple[int, int] = (16, 12)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color="white").save(path)


def test_manifest_generation_on_synthetic_fixture(tmp_path: Path) -> None:
    originals = tmp_path / "data/raw/originals/bedroom"
    annotations = tmp_path / "data/raw/annotations/bedroom"
    drawing_dir = tmp_path / "data/raw/immediate"
    source = originals / "high_sun_example.jpg"
    annotation = annotations / "high_sun_example.xml"
    drawing = drawing_dir / "w2_1_high_bedroom.jpg"
    _image(source, (20, 10))
    _image(drawing, (30, 15))
    annotation.parent.mkdir(parents=True, exist_ok=True)
    annotation.write_text("<annotation/>", encoding="utf-8")

    rows = build_manifest(
        project_root=tmp_path,
        condition_dirs={"immediate": drawing_dir},
        originals_dir=tmp_path / "data/raw/originals",
        annotations_dir=tmp_path / "data/raw/annotations",
        output_path=None,
    )

    assert len(rows) == 1
    row = rows[0]
    assert row["participant_id"] == "immediate:w2"
    assert row["scene_id"] == "high_sun_example"
    assert row["source_width"] == 20
    assert row["drawing_height"] == 15
    assert row["annotation_exists"] is True


def test_manifest_order_is_deterministic(tmp_path: Path) -> None:
    drawing_dir = tmp_path / "data/raw/schema"
    _image(drawing_dir / "c2_1_bedroom.jpg")
    _image(drawing_dir / "c1_1_bedroom.jpg")
    kwargs = {
        "project_root": tmp_path,
        "condition_dirs": {"schema": drawing_dir},
        "originals_dir": tmp_path / "data/raw/originals",
        "annotations_dir": tmp_path / "data/raw/annotations",
        "output_path": None,
    }

    first = build_manifest(**kwargs)
    second = build_manifest(**kwargs)

    assert first == second
    assert [row["record_id"] for row in first] == [
        "schema:c1_1_bedroom",
        "schema:c2_1_bedroom",
    ]


def test_manifest_includes_metadata_declared_missing_drawing(tmp_path: Path) -> None:
    drawing_dir = tmp_path / "data/raw/schema"
    drawing_dir.mkdir(parents=True)
    metadata = {
        "data": {
            "latestVersion": {
                "files": [
                    {
                        "label": "c1_1_bedroom.jpg",
                        "directoryLabel": None,
                    }
                ]
            }
        }
    }
    (drawing_dir / "dataverse-metadata.json").write_text(
        json.dumps(metadata), encoding="utf-8"
    )

    rows = build_manifest(
        project_root=tmp_path,
        condition_dirs={"schema": drawing_dir},
        originals_dir=tmp_path / "data/raw/originals",
        annotations_dir=tmp_path / "data/raw/annotations",
        output_path=None,
    )

    assert len(rows) == 1
    assert rows[0]["drawing_exists"] is False
    assert rows[0]["drawing_path"] == "data/raw/schema/c1_1_bedroom.jpg"
