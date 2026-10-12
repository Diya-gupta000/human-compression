# Data dictionary

## Manifest granularity

`data/manifests/data_manifest.csv` contains one row per locally available
drawing/reconstruction image. Source photographs and LabelMe annotations are
reused across many drawings, so they are referenced from reconstruction rows
rather than represented as independent rows. Unreferenced source files (for
example, the 30 medium-memorability foils) are reported as orphan files by the
validator and remain preserved in raw storage.

The category/schema condition was drawn from a category name without a reference
photograph. Its `scene_id` is therefore `category:<normalized-category>`, while
`source_image_path` and `annotation_path` are intentionally empty. This is a
category-level identifier, not an inferred source-image identifier.

## Columns

| Column | Meaning |
|---|---|
| `record_id` | Deterministic ID: condition plus drawing filename stem. |
| `scene_id` | Exact source-image stem when uniquely matched; category-level ID for schema drawings; empty when ambiguous. |
| `participant_id` | Condition-namespaced participant code parsed only from a documented filename pattern. |
| `condition` | One of `delayed`, `immediate`, `copy`, or `schema`. |
| `source_image_path` | Repository-relative path to the uniquely matched high/low source scene. Empty for schema or ambiguity. |
| `drawing_path` | Repository-relative path to the reconstruction JPEG/PNG. |
| `annotation_path` | Repository-relative path to the matching LabelMe XML file when present. |
| `source_width`, `source_height` | Source-image pixel dimensions read by Pillow. |
| `drawing_width`, `drawing_height` | Drawing pixel dimensions read by Pillow. |
| `source_exists` | Whether the source path exists locally. False by design for schema rows. |
| `drawing_exists` | Whether the drawing path exists locally. |
| `annotation_exists` | Whether the annotation path exists locally. False by design for schema rows. |
| `notes` | Semicolon-separated provenance or ambiguity notes. |

## Filename grammars

The official Dataverse descriptions document these forms:

- delayed: `<participant>_<order>_<high|low>_<scene>.jpg`
- immediate: `w<participant>_<order>_<high|low>_<scene>.jpg`
- copy/image drawing: `c<participant>_<order>_<high|low>_<scene>.jpg`
- schema/category drawing: `c<participant>_<order>_<scene>.jpg`

The source notes say missing delayed/immediate identities may be replaced with
question marks; observed placeholder-like names are retained but not decoded.
Participant codes are namespaced by condition because the source explicitly
states that numbers do not translate across experiment codes.

