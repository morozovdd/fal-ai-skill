# Session Contract

The `fal` operator persists sessions as JSON files under `.fal/sessions/` by default.

## Required top-level fields

- `schema_version`: integer version for forward compatibility
- `session_id`: stable identifier used by all adapters
- `created_at`, `updated_at`: ISO-8601 timestamps
- `stage`: current workflow stage
- `intent`: current plain-language task description
- `last_command`: most recent CLI command
- `constraints`: user-facing controls such as pinned model, budget, and skipped phases
- `task_profile`: classified modality and search metadata
- `assets`: uploaded file metadata and resulting fal URLs
- `discovery`: search query, category, and ranked candidates
- `pricing`: pricing snapshot captured during planning
- `schemas`: schema cache keyed by model ID
- `selection`: selected final model and chosen probe model
- `probe_runs`: chronological record of probe attempts
- `final_run`: final execution payload and response
- `refinements`: feedback and steering history
- `jobs`: async request metadata if a command chooses to persist separate job records
- `notes`: free-form warnings such as schema lookup failures

## Adapter rules

- Adapters should treat the session file as the source of truth for resumable state.
- Adapters should invoke the CLI to create or mutate sessions instead of writing fields directly.
- Future adapters may read the session for display purposes, but they should avoid creating a parallel state model.
