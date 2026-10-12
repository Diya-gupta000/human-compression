#!/usr/bin/env python3
"""Download immutable public Bainbridge drawing data from official endpoints."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = PROJECT_ROOT / "data" / "raw"
DATAVERSE_API = "https://dataverse.harvard.edu/api"
DATASETS = {
    "schema": "doi:10.7910/DVN/G68DAH",
    "delayed": "doi:10.7910/DVN/BBRTRO",
    "copy": "doi:10.7910/DVN/1VRU1T",
    "immediate": "doi:10.7910/DVN/FVMI5W",
}
ANNOTATION_URL = (
    "https://www.wilmabainbridge.com/datasets/memorydrawings/LabelMeAnnotations.zip"
)
USER_AGENT = "human-compression/0.1 (research data audit)"


def _request(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def _read_json(url: str) -> dict:
    with urllib.request.urlopen(_request(url), timeout=60) as response:
        return json.load(response)


def _checksum(path: Path, algorithm: str = "md5") -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_immutable(
    url: str,
    destination: Path,
    expected_md5: str = "",
    local_source: Path | None = None,
) -> str:
    if destination.exists():
        if expected_md5 and _checksum(destination) != expected_md5.lower():
            raise RuntimeError(
                f"refusing to overwrite checksum mismatch: {destination}"
            )
        return "existing"
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    if (
        local_source is not None
        and local_source.is_file()
        and expected_md5
        and _checksum(local_source) == expected_md5.lower()
    ):
        shutil.copyfile(local_source, temporary)
        temporary.replace(destination)
        return "copied"
    for attempt in range(1, 7):
        try:
            with (
                urllib.request.urlopen(_request(url), timeout=120) as response,
                temporary.open("wb") as output,
            ):
                shutil.copyfileobj(response, output, length=1024 * 1024)
            if expected_md5 and _checksum(temporary) != expected_md5.lower():
                raise RuntimeError(f"checksum mismatch after download: {destination}")
            temporary.replace(destination)
            return "downloaded"
        except (HTTPError, URLError, OSError, TimeoutError, RuntimeError):
            if attempt == 6:
                raise
            time.sleep(min(2**attempt, 30))
    raise AssertionError("unreachable")


def _dataset_metadata(persistent_id: str) -> dict:
    quoted = urllib.parse.quote(persistent_id, safe="")
    return _read_json(f"{DATAVERSE_API}/datasets/:persistentId/?persistentId={quoted}")


def download_drawings(
    *, workers: int, metadata_only: bool, selected_conditions: set[str] | None = None
) -> None:
    for condition, persistent_id in DATASETS.items():
        if selected_conditions and condition not in selected_conditions:
            continue
        destination = RAW_ROOT / condition
        destination.mkdir(parents=True, exist_ok=True)
        metadata_path = destination / "dataverse-metadata.json"
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        else:
            metadata = _dataset_metadata(persistent_id)
            metadata_path.write_text(
                json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
            )
        files = metadata["data"]["latestVersion"]["files"]
        print(f"{condition}: {len(files)} public files ({persistent_id})")
        if metadata_only:
            continue

        def fetch(
            item: dict,
            target_dir: Path = destination,
            target_condition: str = condition,
        ) -> tuple[str, str]:
            data_file = item["dataFile"]
            checksum = data_file.get("checksum", {})
            md5 = checksum.get("value", "") if checksum.get("type") == "MD5" else ""
            label = item["label"]
            alternate_condition = (
                "copy" if target_condition == "immediate" else "immediate"
            )
            alternate = RAW_ROOT / alternate_condition / label
            status = _download_immutable(
                f"{DATAVERSE_API}/access/datafile/{data_file['id']}",
                target_dir / label,
                md5,
                alternate,
            )
            return label, status

        counts = {"downloaded": 0, "copied": 0, "existing": 0, "failed": 0}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(fetch, item): item["label"] for item in files}
            for number, future in enumerate(as_completed(futures), start=1):
                label = futures[future]
                try:
                    _, status = future.result()
                    counts[status] += 1
                except Exception as exc:  # keep checking independent files
                    counts["failed"] += 1
                    print(f"  FAILED {label}: {exc}")
                if number % 50 == 0 or number == len(futures):
                    print(f"  {number}/{len(futures)} checked; latest={label}")
        print(
            f"  downloaded={counts['downloaded']} copied={counts['copied']} "
            f"existing={counts['existing']} failed={counts['failed']}"
        )
        if counts["failed"]:
            raise RuntimeError(
                f"{condition}: {counts['failed']} files failed; rerun to resume"
            )


def _copy_zip_member(
    archive: zipfile.ZipFile, member: zipfile.ZipInfo, destination: Path
) -> None:
    content = archive.read(member)
    if destination.exists():
        if destination.read_bytes() != content:
            raise RuntimeError(
                f"refusing to overwrite differing raw file: {destination}"
            )
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)


def download_annotations(*, metadata_only: bool) -> None:
    if metadata_only:
        print(f"annotations: {ANNOTATION_URL}")
        return
    archive_path = RAW_ROOT / "annotations" / "LabelMeAnnotations.zip"
    status = _download_immutable(ANNOTATION_URL, archive_path)
    print(f"annotations archive: {status}")
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            name = Path(member.filename)
            if member.is_dir() or "__MACOSX" in name.parts or name.name.startswith("."):
                continue
            parts = name.parts
            if name.suffix.lower() == ".jpg":
                category = parts[1]
                _copy_zip_member(
                    archive, member, RAW_ROOT / "originals" / category / name.name
                )
            elif name.suffix.lower() == ".xml":
                category = parts[1]
                _copy_zip_member(
                    archive, member, RAW_ROOT / "annotations" / category / name.name
                )
            elif name.name == "!!labelmedata-readme.txt":
                _copy_zip_member(archive, member, RAW_ROOT / "annotations" / name.name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-only", action="store_true")
    parser.add_argument("--annotations-only", action="store_true")
    parser.add_argument(
        "--condition",
        action="append",
        choices=sorted(DATASETS),
        help="download only this condition; repeat to select more than one",
    )
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    download_annotations(metadata_only=args.metadata_only)
    if not args.annotations_only:
        download_drawings(
            workers=args.workers,
            metadata_only=args.metadata_only,
            selected_conditions=set(args.condition or []),
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
