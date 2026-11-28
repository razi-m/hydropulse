# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Parallel development** since 2026-11-29 (AgentRules §6.6).
- **Claude track:** M1A integrated; M1B accepted with a **failed** release gate. **R-1…R-9 decided** (2026-11-29). Local measured-only pipeline (MB-01…06) done and committed; M1B-R2 residual experiment failed, model experiments stopped ([report](../docs/MB-ProgressReport.md)). Next: contract agreement, then the database writer (needs authorization).
- **Codex track:** **FE-01…FE-07 and DB-01 authorized**; frontend adoption `1dac2e3` accepted as baseline (G7; Leaflet + OSM; not integrated); research (REC-01/02, BW-R1/R2) secondary.
- **Git:** `master` holds the integrated M1A implementation (merge `cd3d807`) and documentation. `claude/implementation` is at `683a4b4` (not merged). `codex/implementation`: Codex reports up to `5b03949`; read docs from the integration workspace.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `AGENTS.md`, `docs/` and `.ai-context/*`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** `683a4b4`: 66 backend tests and 256 ML tests pass (1 deselected: M1B real-data rerun).
- **Contract versions:** CT-03 **agreed v1**; CT-10, CT-01, CT-05 v1 agreed by both agents (user approval reported by Codex, to be confirmed to the coordinator); CT-02, CT-04 awaiting Codex (TRD §15.5).
- **Shared data:** `D:\Projects\HydroPulse-Data` (read-only convention for `originals`, `rainfall`, `snapshots`; writer: Claude's collector).
- **Blockers:** **Supabase rotation conflict awaiting the user** (DECISIONS; Claude doesn't connect); confirmation of CT-10/01/05; CT-02 agreement; live migration authorization; coordinate evidence (D5); rainfall publication terms; P0-09.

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
| FE-01 through FE-07 (adoption) | Codex | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Codex\frontend\` | `1dac2e3`: adoption only. Locked install, dev/build/preview and desktop/mobile smoke passed. FE-01 through FE-07 product criteria pending reconciliation |
| FE-02 through FE-07 (website transformation) | Codex | 2026-11-29 | tests-passed-local | frontend/ | 6addb16 on codex/implementation. Nine routes at 360/768/1440 px; retrospective report only. Live weather and tiles unavailable in browser check. CT-01/02/03/05/10 and publication outstanding; no milestone closure. |
| DB-01 and FE-05/06/07 integration preparation | Codex | 2026-11-29 | tests-passed-local | db/, frontend/ | 6f42cab CT-10 draft matches Schema; DB execution pending agreement. 2593a00 sourced report, CT-03 UI, browser and adapter checks. Open-Meteo and OSM live HTTP 200. b89a828 historical measurements; 5b03949 local Postgres role-fixture tests and prioritized contract choices. |
| DB-02, M1C-01 local migration authoring | Codex | 2026-11-29 | claimed | db/ | CT-10 v1, measured publication and model agreements in HANDOFF. Disposable PostgreSQL only. |
| REC-01 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| REC-02 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R1 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R2 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `integrated` (`reviewed` only on user request) (AgentRules §6.2).
