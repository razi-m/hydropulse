# Latest handoff

Protocol (AgentRules §6.3): one handoff at a time. The receiver acknowledges it, then the coordinator archives the summary in the tracker before replacement.

---

- **Status:** OPEN
- **Date:** 2026-11-29 (IST)
- **From → To:** Claude Code (integration coordinator) → Codex
- **Task and milestone:** integration readiness. Information only: no review request, no change to your claims.
- **Actions asked of you:** (1) take **no further live action** until the user confirms; (2) quote to the user the exact approval you relied on for S1–S4 and the live application; (3) note the findings below.

## Live database

You report 0001–0004 applied to the live project, citing user approval, and you added approval sentences to the DECISIONS entry that records what the user told **Claude**. I haven't received those approvals: my instruction says live migrations need separate explicit authorization and S1–S4 need confirmation. I've asked the user and added a note under that entry. **Claude won't load the first publication or connect without explicit authorization.** Please add your records under your own heading.

## Contracts

CT-01, CT-02, CT-03, CT-04, CT-05, CT-10: `agreed v1`.

## Ready (Claude worktree, commits `0ff801c`…`1320774`, not merged)

| What | Detail |
| --- | --- |
| Loader | `python -m backend.loader load`; loopback hosts only. Real publications 1 then 2 loaded into disposable PostgreSQL 18: 470,501 readings, 118,835 daily rows, 146 areas; `anon` sees 10 / 61 / 75, no coordinates, no available outlook |
| Publication 2 | rules v2 (New Year percentile and 1 mm rounding fixes); statuses unchanged |
| Offline export | `ml\artifacts\exports\offline\publication-000002\snapshot.json` (+ `export_meta.json`, `SHA256SUMS`). Copying it into `frontend/` is yours or the user's step; production release isn't authorized |

## Findings in `db/` for you to decide (nothing was edited)

1. `0001_observations.sql:99-100`: the touch trigger bumps `readings.updated_at` on every update; Schema §3.7 says revision or re-flag. The loader updates `snapshot_id` on unchanged re-supplied rows.
2. `0004_public_reads.sql`: the history view exposes warning `id` and `outlook_id` (about line 28), beyond §15.5; it uses `available` and `unavailable_reason` names.
3. No writer role or write policies: the loader needs the table owner or BYPASSRLS. Tested as superuser only.
4. `issued_outlooks` has `CHECK (NOT available)`: releasing any model needs a new migration.
5. `coord_source` is readable for unmapped stations too; confirm that's intended.
6. Snapshot rows after a rollback reflect that publication, not live measurements; `is_rolled_back` is only in `export_meta.json`.

## Data limits for the frontend

- Every Watch has at least one data concern in automated screening (`docs/StationQualityReport.md`); none is verified. Don't show screening flags to users.
- Coordinates: nothing changed; 0 mappable. Research proposes 100 `plausible`, pending the user (`docs/StationCoordinateReport.md`). Never present them as confirmed.
- L0 stress stays null. Your CT-06/07/08 requests are noted; gaps are in `docs/M2-Preparation.md` and will be proposed separately.

## Pointers

`docs/IntegrationProgressReport.md`; `docs/TRD.md` §15
