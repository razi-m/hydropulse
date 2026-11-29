# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Parallel development** since 2026-11-29 (AgentRules §6.6).
- **Claude track:** M1A integrated; M1B accepted with a **failed** release gate; model experiments stopped. Measured-only pipeline, database loader (local only), offline export, quality screening, coordinate research, operations and M2 preparation done ([report](../docs/IntegrationProgressReport.md)). No live database access by Claude.
- **Codex track:** **FE-01…FE-07 and DB-01 authorized**; frontend adoption `1dac2e3` accepted as baseline (G7; Leaflet + OSM; not integrated); research (REC-01/02, BW-R1/R2) secondary.
- **Git:** `master` holds the integrated M1A implementation (merge `cd3d807`) and documentation. `claude/implementation` is at `1320774` (not merged). `codex/implementation`: Codex reports up to `2cabd93`; read docs from the integration workspace.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `AGENTS.md`, `docs/` and `.ai-context/*`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** `1320774`: 246 backend and rule tests; 316 ML tests (1 deselected: M1B real-data rerun) before commit. Publication 2 loaded into a disposable PostgreSQL 18.
- **Contract versions:** CT-01, CT-02, CT-03, CT-04, CT-05, CT-10 **agreed v1**. S1–S4 agreed by both agents; the user's confirmation is recorded by Codex and not yet received by the coordinator.
- **Shared data:** `D:\Projects\HydroPulse-Data` (read-only convention for `originals`, `rainfall`, `snapshots`; writer: Claude's collector).
- **Blockers:** user confirmation of the live actions Codex reports (migrations applied) and of S1–S4; authorization for the first live publication; loader live mode and database writer role; coordinate evidence; rainfall publication terms; P0-09. Credential rotation is **not** a blocker.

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
| FE-01 through FE-07 (adoption) | Codex | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Codex\frontend\` | `1dac2e3`: adoption only. Locked install, dev/build/preview and desktop/mobile smoke passed. FE-01 through FE-07 product criteria pending reconciliation |
| FE-02 through FE-07 (website transformation) | Codex | 2026-11-29 | tests-passed-local | frontend/ | 6addb16 on codex/implementation. Nine routes at 360/768/1440 px; retrospective report only. Live weather and tiles unavailable in browser check. CT-01/02/03/05/10 and publication outstanding; no milestone closure. |
| DB-01 and FE-05/06/07 integration preparation | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | 6f42cab CT-10 draft matches Schema; DB execution pending agreement. 2593a00 sourced report, CT-03 UI, browser and adapter checks. Open-Meteo and OSM live HTTP 200. b89a828 historical measurements; 5b03949 local Postgres role-fixture tests and prioritized contract choices. |
| DB-02, M1C-01 local migration authoring and public-read UI | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | 1e9c6e9 and 0a46aa7. Producer export through disposable PostgreSQL, PostgREST and Chromium. CT-02/04 consumer agreement in HANDOFF. Live application pending authorization. |
| M1C live schema verification and independent M2/M2B frontend | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | Exact 1e9c6e9 deployed to rhvmwneyhonpgmletbqc and live role/rollback verification passed. 0922741 and 2cabd93 verified. First publication Claude-owned. |
| REC-01 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| REC-02 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R1 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R2 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `integrated` (`reviewed` only on user request) (AgentRules §6.2).
