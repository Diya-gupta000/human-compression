# human-compression

`human-compression` studies human visual memory as a selective, task-dependent
lossy-compression system. The repository is currently in **Week 3: data
acquisition and audit**. It does not run hypothesis tests or compute CLIP,
DINO, SSIM, object-retention, spatial-retention, or scene-graph results.

## Public dataset

The project uses the public drawing data for Bainbridge, Hall, and Baker (2019),
*Drawings of real-world scenes during free recall reveal detailed object and
spatial information in memory*, Nature Communications 10:5
([paper](https://doi.org/10.1038/s41467-018-07830-6)). The authors' official
[dataset page](https://www.wilmabainbridge.com/memorydrawings.html) links to:

- four Harvard Dataverse datasets: delayed recall, immediate recall, image
  drawing (copy), and category drawing (schema);
- an archive containing 90 source/foil scene images and 60 LabelMe XML object
  annotations; and
- scoring experiment code, which is out of scope for this repository.

The four drawing datasets are marked **CC0 1.0** in Harvard Dataverse. The
source photographs originate in the SUN database (via the Image Memorability
and FIGRIM datasets), so this repository does not redistribute raw images.
All files below `data/raw/` are ignored by Git and must remain immutable after
download. Provenance details and unresolved usage questions are recorded in
[`docs/DATA_AUDIT.md`](docs/DATA_AUDIT.md).

## Setup

Python 3.11 or newer is required.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Download the public data from the documented official endpoints:

```bash
python scripts/download_data.py
```

The download is approximately 6.1 GB plus the annotation archive. Existing
files are checksum-checked and never overwritten. To inspect the workflow
without downloading drawings, use `python scripts/download_data.py --metadata-only`.

Build the manifest, validate every local image, and refresh the audit:

```bash
python scripts/audit_data.py
```

The audit command writes `data/manifests/data_manifest.csv`,
`data/manifests/data_audit.json`, and `docs/DATA_AUDIT.md`. It exits nonzero
when serious integrity errors are found. Run tests and linting with:

```bash
pytest
ruff check .
```

## Data policy

- Never edit files in `data/raw/`.
- Regenerate manifests and audit outputs from code.
- Treat ambiguous filenames as audit findings; do not guess participant or
  source-scene identities.
- Do not add raw images to Git, even when an upstream dataset uses a permissive
  license, until the source-image redistribution terms have been reviewed.
- Keep reusable data logic in `src/human_compression/`, not notebooks.

