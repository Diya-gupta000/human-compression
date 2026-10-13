# Repository Instructions

## Research journal

After every substantive research session, update both journal files before ending the session:

1. Update `docs/research_log.md` using the internal logging rules below.
2. Update `docs/public_updates.json` with a public-facing account of the same evidence-backed work.

A substantive research session changes or evaluates the project's research. Examples include analyzing data, running or interpreting an experiment, revising a scientific model or hypothesis, or reaching an evidence-based finding. Repository setup, formatting-only changes, routine maintenance, and administrative work are not substantive research and must not create an entry.

### Internal research log

- Keep `docs/research_log.md` chronological and use exactly one `## YYYY-MM-DD` heading per Los Angeles calendar date (`America/Los_Angeles`).
- Under the date heading, write one natural paragraph of 4–6 sentences in simple language using “we.” Describe completed work, evidence or outputs examined, relevant setbacks or limitations, what was learned, and next steps when the session supports them.
- Base entries only on evidence available in the current conversation, observed commands and results, relevant repository changes, and research notes supplied by the user. Do not invent results, failures, explanations, meetings, or accomplishments.
- Clearly distinguish completed work from plans and preliminary findings from validated conclusions. A code change alone is not proof that an experiment succeeded.
- Before editing an existing date, read its entry and integrate the new information without duplicating work or losing collaborators' contributions. If a merge conflict affects the journal, combine all supported contributions rather than selecting one version.
- Preserve earlier entries. If later evidence corrects an earlier entry, add an explicit dated correction instead of silently rewriting history.
- Add a short `Evidence:` line below the paragraph with repository-relative result paths or commit IDs when available. Do not include local computer paths.
- Do not backfill historical work from guesses.
- Do not record credentials, secrets, private correspondence, personal information, or unpublished participant-level data.

### Public website updates

- The project key is `HCR`.
- Keep `docs/public_updates.json` as a valid JSON array.
- Every entry must contain exactly these fields:
  - `id`: `HCR-YYYY-MM-DD`
  - `project`: `HCR`
  - `date`: the session date in `America/Los_Angeles`, formatted `YYYY-MM-DD`
  - `text`: one natural paragraph of 3–5 sentences, written in simple language using “we”
- Describe completed work, relevant setbacks, what was learned, and next steps only when supported by evidence.
- Clearly distinguish preliminary findings from validated conclusions. Do not invent results or explanations.
- Exclude private correspondence, personal information, credentials, unpublished participant data, and local computer paths.
- Keep one entry per project per date. If more substantive work happens on the same date, read the existing entry and integrate the new information without duplication or loss of collaborators' contributions.
- Preserve all previous entries. When later work corrects a prior update, explicitly describe the correction in the later entry rather than silently changing history.
- Do not backfill historical work from guesses.
- Validate the JSON after every edit.

Do not automatically commit or push journal changes. They travel with the project's normal commits.
