# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Parallel development** since 2026-11-29 (AgentRules §6.6).
- **Claude track:** M1A integrated; M1B failed gate preserved; forecasting paused. Pipeline, loader (local and live read-only), export, coordinates, L0, CT-06…09 proposals and operations done ([report](../docs/M1C-M2-ProgressReport.md)). First live publication waits for D-14…D-17. No live write by Claude.
- **Codex track:** **FE-01…FE-07 and DB-01 authorized**; frontend adoption `1dac2e3` accepted as baseline (G7; Leaflet + OSM; not integrated); research (REC-01/02, BW-R1/R2) secondary.
- **Git:** `master` holds the integrated M1A implementation (merge `cd3d807`) and documentation. `claude/implementation` is at `ed4710d` (not merged). `codex/implementation`: `d46e713`; read docs from the integration workspace.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `AGENTS.md`, `docs/` and `.ai-context/*`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** `ed4710d`: backend 642 passed; ML 487 passed, 1 skipped, 1 deselected.
- **Contract versions:** CT-01, 02, 03, 04, 05, 10 **agreed v1**; CT-06…09 producer proposals awaiting Codex and user.
- **Shared data:** `D:\Projects\HydroPulse-Data` (read-only convention for `originals`, `rainfall`, `snapshots`; writer: Claude's collector).
- **Blockers:** D-14…D-17 for the first publication; Codex reply on CT-06…09; publisher answers; rainfall publication terms; P0-09.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| M1A-01 | Claude | 2026-11-28 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | Commit `d302a22` (loader later changed in `05fd552`); M1A approved; `cd3d807` |
| M1A-02 | Claude | 2026-11-28 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | `05fd552`; M1A approved; `cd3d807` |
| M1A-03, T-DATA | Claude | 2026-11-29 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | `87513e8`; M1A approved; `cd3d807` |
| M1A-04, T-LOCAL, T-RAW-RO | Claude | 2026-11-29 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | `b9845c3`; M1A approved; `cd3d807` |
| M1A-05 | Claude | 2026-11-29 | integrated | `docs/` | Decisions approved |
| M1B-01…07, T-ML | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `76328d6`; [report](../docs/M1B-EvaluationReport.md); accepted (G1), release gate failed; preserve unchanged |
| M1B-R | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\research\`, `docs/` | `1336fc9`; no locked evaluation |
| M1C-00, M1C-02 (fetch and archive part) | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\backend\`, `D:\Projects\HydroPulse-Data\` | `5e63186`; no database |
| MB-01…06 (measured-only local pipeline) | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\backend\`, `ml\hydropulse_ml\` | `fc65713`, `11ad17d`; no database; not merged |
| M1B-R2 (seasonal residual experiment), rainfall forecast research | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\research\`, `docs/` | `683a4b4`; negative result; nothing downloaded |
| M1C-02 database loader (local PostgreSQL only) | Claude | 2026-11-29 | tests-passed-local | `backend\loader\`, `backend\tests\test_loader_*.py`, `backend\requirements.txt` | `62675d9`; local PostgreSQL only |
| M1C-07a offline export, CT-02/CT-04 producer | Claude | 2026-11-29 | tests-passed-local | `backend\pipeline\offline_export.py`, `backend\tests\test_offline_export.py` | `693feb4`; no frontend file written |
| Coordinate verification research (D5) | Claude | 2026-11-29 | implemented-local | `docs\StationCoordinateReport.md`, `ml\artifacts\coordinates\` | report in `docs/`; proposals only; no status changed |
| Station quality diagnostics | Claude | 2026-11-29 | tests-passed-local | `ml\hydropulse_ml\quality*.py`, `ml\tests\test_quality.py`, `docs\StationQualityReport.md` | `6aba1de`; thresholds unapproved |
| Pipeline operational readiness | Claude | 2026-11-29 | tests-passed-local | `backend\pipeline\{collect,fetch,archive,ckan,imd,run,store}.py`, `backend\scripts\`, `docs\Runbook.md` | `0ff801c`; online collection verified; not scheduled |
| M2 preparation (no unapproved rules) | Claude | 2026-11-29 | tests-passed-local | `ml\hydropulse_ml\l0*.py`, `ml\tests\test_l0.py`, `backend\config\l0*`, `docs\M2-Preparation.md` | `1320774`; not wired in; decisions pending |
| M1C live preflight, writer permissions, first publication | Claude | 2026-11-29 | tests-passed-local | `backend\loader\`, `backend\tests\test_loader_*.py` | `339a6db`; live read-only; publication not run |
| M2 L0 stress preparation; Watch verification review | Claude | 2026-11-29 | tests-passed-local | `ml\hydropulse_ml\{l0,watch_review}*.py`, `backend\config\l0*`, `docs\L0AndWatchReview.md` | `843fdef` |
| CT-07, Action Planner producer | Claude | 2026-11-29 | tests-passed-local | `backend\actions\`, `backend\config\action*`, `docs\ActionPlannerContract.md` | `7e23dc1` |
| CT-06, Borewell Check evaluator | Claude | 2026-11-29 | tests-passed-local | `ml\hydropulse_ml\borewell*.py`, `backend\config\borewell*`, `docs\BorewellContract.md` | `a40be18` |
| CT-08, exploitation-category sources | Claude | 2026-11-29 | tests-passed-local | `ml\hydropulse_ml\exploitation*.py`, `docs\ExploitationData.md` | `8298e77` |
| Operations monitoring; CT-09 and M3 backend foundations | Claude | 2026-11-29 | tests-passed-local | `backend\ops\`, `backend\notify\`, `backend\scripts\`, `docs\Runbook.md`, `docs\M3Foundations.md` | `b7622c5` |
| FE hybrid design transformation (D-25, D-26) | Claude (temporary) | 2026-11-29 | claimed | `D:\Projects\HydroPulse-Codex\frontend\` | Continues Codex's uncommitted work from `d46e713` (backup in `Documents\HydroPulse-Frontend-Transformation`). Codex: don't edit `frontend/` until the return handoff |
| FE-01 through FE-07 (adoption) | Codex | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Codex\frontend\` | `1dac2e3`: adoption only. Locked install, dev/build/preview and desktop/mobile smoke passed. FE-01 through FE-07 product criteria pending reconciliation |
| FE-02 through FE-07 (website transformation) | Codex | 2026-11-29 | tests-passed-local | frontend/ | 6addb16 on codex/implementation. Nine routes at 360/768/1440 px; retrospective report only. Live weather and tiles unavailable in browser check. CT-01/02/03/05/10 and publication outstanding; no milestone closure. |
| DB-01 and FE-05/06/07 integration preparation | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | 6f42cab CT-10 draft matches Schema; DB execution pending agreement. 2593a00 sourced report, CT-03 UI, browser and adapter checks. Open-Meteo and OSM live HTTP 200. b89a828 historical measurements; 5b03949 local Postgres role-fixture tests and prioritized contract choices. |
| DB-02, M1C-01 local migration authoring and public-read UI | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | 1e9c6e9 and 0a46aa7. Producer export through disposable PostgreSQL, PostgREST and Chromium. CT-02/04 consumer agreement in HANDOFF. Live application pending authorization. |
| M1C live schema verification and independent M2/M2B frontend | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | Exact 1e9c6e9 deployed to rhvmwneyhonpgmletbqc and live role/rollback verification passed. 0922741 and 2cabd93 verified. First publication Claude-owned. |
| M1C writer and M2/M2B/M3 foundations | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | 84a4902 locally tested role proposal, d46e713 frontend/browser checks. Await loader compatibility and live role authorization, populated publish, CT-06/07/08/09. |
| REC-01 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| REC-02 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R1 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R2 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `integrated` (`reviewed` only on user request) (AgentRules §6.2).
