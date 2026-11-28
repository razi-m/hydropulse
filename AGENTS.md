# Project instructions

This repository uses Context Bridge to hand off development between Codex CLI and Claude Code.

- Follow existing project architecture and requirements. Do not invent requirements or silently change documented decisions.
- Treat source code and Git as authoritative. Respect existing uncommitted changes.
- Do not commit, push, reset, clean, or overwrite changes without explicit authorization.
- When the user explicitly requests a handoff, prepare, or resume, use the `context-bridge` skill.
- Shared project information is in `.ai-context/PROJECT.md`, `STATE.md`, `DECISIONS.md`, and `HANDOFF.md`; these are not automatically authoritative over live code.
- Keep handoffs concise. Never put secrets or credentials in shared context.

Add repository-specific instructions below.

## File placement

- `frontend/` owns UI code, frontend assets, frontend tests, and frontend-specific configuration.
- `backend/` owns API routes, server logic, backend tests, and backend-specific configuration.
- `db/` owns schemas, migrations, seed files, and database scripts.
- `ml/` owns notebooks, preprocessing, training, evaluation, and model inference wrappers. Put local datasets in `ml/data/` and exported models and other generated ML artifacts in `ml/artifacts/`.
- Put every new `.md` file in `docs/`, including READMEs, setup guides, architecture notes, and submission notes. Keep existing Markdown files, including `AGENTS.md`, `CLAUDE.md`, and those in `.ai-context/`, at their current paths.
- For features that span components, put each file in the folder that owns it. A prediction endpoint goes in `backend/`, its inference wrapper in `ml/`, and any associated migration in `db/`.
- Repo-wide tooling configuration may stay at the root when it applies to the whole project. Keep component-specific configuration with its component.
- When the problem statement arrives, read it and check the judging and submission requirements before choosing a stack or starting implementation.
