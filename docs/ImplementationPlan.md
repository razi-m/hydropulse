# HydroPulse: Implementation Plan

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28).** Post-approval amendments 4.1 are listed in [TRACKER.md](TRACKER.md). §2 (dual-agent ownership, contracts, dependency amendments PA-00…PA-07, worktree plan) is a post-approval operational amendment, **approved by the user 2026-11-28**, amended **2026-11-29** for parallel development (PA-08…PA-11): no routine cross-agent review, and a frontend and database track alongside the ML track. |
| **Date** | 2026-11-28 |
| **Time limit** | None. Each milestone ends at a **go/no-go gate**; work proceeds in priority order. |

- **Priority:** P0 = M0–M1 · P1 = M2 · P2 = M3 · P3 = M4–M5.
- **Complexity:** S = small, single concern · M = several files or a test suite · L = multi-step, needs its own checkpoint.
- **Status:** `todo`, `in-progress`, `blocked`, `done`, `deferred`. `done` means implemented, verified by the owner's mandatory tests and integrated. A locally verified task can unlock the same agent's next task inside an authorized milestone (local progression, AgentRules §6.2) without being `done`. Finer stages (claimed → implemented-local → tests-passed-local → integrated) are tracked in `.ai-context/STATE.md` "Active claims" (AgentRules §6.2).
- **Owner:** `Claude` (ML, data, backend: `ml/`, `backend/`), `Codex` (frontend, database: `frontend/`, `db/`), `User`, or `Joint` with a named coordinator. Each owner tests and verifies its own work; there is no routine cross-agent review (PA-08). Split tasks keep traceability to the original ID ("traces to …").

## 1. Milestones and gates

**Gate rule:** a milestone passes only when all of its **mandatory** criteria hold. Any failed security, data-integrity, leakage or mandatory functional test **blocks** the gate. Optional items, or items with an approved fallback, may be deferred if the fallback works and the deferral is recorded in the tracker. An XGBoost model that fails its release gate is a **valid outcome**, not a failed milestone: the observed-only fallback applies and no accuracy is claimed.

| Milestone | Goal | Mandatory gate criteria | Optional / fallback allowed |
| --- | --- | --- | --- |
| **M0 Phase 0** | Final docs and decisions | Revision 4 approved by the user (**done 2026-11-28**); P0-09 done or limitation recorded; tracker current | — |
| **M1A Data feasibility** | Bachupally: identity, cleaning, daily series, reproducible audit | T-DATA, T-LOCAL and **T-RAW-RO** pass; audit artifacts saved (M1A-04); suspect thresholds and `min_training_rows` confirmed or changed and recorded (M1A-05); **no Supabase or network access** | If Bachupally fails validation, swap to the next 2022-start candidate |
| **FE Frontend foundation** (Codex, parallel to M1A–M1B) | App, design system, shell, map and information components on labelled fixtures | FE-07 passes: clean build, component tests, 360 px and 1440 px, keyboard and focus behaviour, loading/empty/error states, no dependency on the ML engine or a database. Does **not** count towards any real-data criterion | Components that need an unagreed contract stay provisional |
| **M1B ML proof of concept** | Bachupally XGBoost, backtests, benchmarks, intervals, Watch logic, warning evaluation | T-ML passes, including the **R04 boundary and leakage tests**; weekly cutoffs on Mondays (D4); plateau results as diagnostic only (D1); evaluation report with model ID; results reviewed with the user | Gate fail → observed-only; too few calibration errors → no interval |
| **M1C One station end to end** | Supabase publication, map, details, history, Report Card, offline JSON | Migrations applied; frontend verified against the applied migrations and a successful real publication; T-AUTH-1, T-PUB-B, T-PUB-D, T-R06-B, T-R06-D, T-R07 and M1C-07v pass (each agent's results listed separately); security condition on unrotated credentials recorded; Bachupally works end to end at 360 px and 1440 px; offline JSON fallback works | — |
| **M2 Groundwater MVP** | Qualified pilot, scheduled refresh, list, station search, exploitation layer, Report Card | Mandatory items of the §5 checklist pass; station-name search works without MapTiler; T-ACT-1 passes; L0 shown for every published station | MapTiler place search (needs S-03); exploitation layer may ship as an explicit "unavailable" state; actions whose sources REC-01 couldn't verify ship labelled "general guidance" |
| **M2B Borewell check and society actions** | E3 L1 Borewell check (browser-local), Action Planner v2 (society scope), exceedance reliability on the Report Card | T-BW (including published quantiles), T-ACT and T-SIM pass (both evaluators); no request carries profile fields; every shown action has a verified source or the "general guidance" label; caveats shown on every borewell result | Rooftop-harvesting volume only once REC-02 is verified; probability hidden for stations whose forecast failed its gate |
| **M3 Personalization** | OTP, saved areas, account controls, WhatsApp, saved borewell profiles and failure logs | T-AUTH-2a and T-AUTH-2b pass, including **R05**; OTP UI flow works with a Supabase test number; no duplicate alert on rerun or crash simulation | Live SMS on the Twilio trial (M3-03) and WhatsApp delivery may be recorded as failed with reasons if the provider limits them |
| **M4 Advanced intelligence** | Rainfall, decline velocity, longer horizons, JalDrishti engines | Each feature beats or matches the existing backtest on identical cutoffs | — |
| **M5 Product expansion** | PWA, mobile app, more channels, wider coverage | Per-release checks | — |

## 2. Dual-agent ownership, contracts and dependencies

*Post-approval operational amendment, **approved by the user 2026-11-28**. It adds ownership and coordination. It does not change product scope, task content, priorities, tests or mandatory gate criteria.*

### 2.1 Ownership and parallel tracks

Each agent implements, tests and verifies its own column. The two tracks run at the same time and meet at contracts and integration checkpoints.

| Stage | Claude track (`ml/`, `backend/`) | Codex track (`frontend/`, `db/`) | Contracts and joint integration | User |
| --- | --- | --- | --- | --- |
| Now | M1A (complete locally; at its gate) | FE-01…07, DB-01; research when useful | CT-10 once DB-01 drafts it | M1A gate; D1–D8 |
| Next | M1B-01…07, T-ML | DB-02; remaining FE work | Draft CT-01, CT-02, CT-03 (Claude CT-03, CT-05) | M1B gate |
| M1C | M1C-00, M1C-02, M1C-07a, T-PUB-B, T-R06-B, T-R07, S-05 | M1C-01, 03–06, 07b, T-PUB-D, T-R06-D, T-AUTH-1 | CT-04; M1C-07v; real-data integration | Rotation before DB access; M1C gate |
| M2 | M2-01, 02, 03, 06a, 10, 11a, T-ACT-1 | M2-04a/b, 05, 06b, 07, 08, 09, 11b, 12 | CT-07, CT-08; V-01 | M2 gate |
| M2B | M2B-01, SIM-01, SIM-02, T-SIM | M2B-02…05, SIM-02b, T-BW, T-ACT-2 | CT-06 vectors | M2B gate |
| M3 | M3-04a, M3-05, M3-07, T-AUTH-2b | M3-01, 02, 04b, 06, T-AUTH-2a | CT-09; M3-03 (coordinator Codex + user) | M3 gate |
| M4–M5 | Rainfall, velocity, longer horizons, E3 L2/L3, E4, E5, delivery, voice, extraction (planned) | DB changes, advanced UI, PWA, mobile, accessibility, settings (planned) | Per future plan | Gates |

Rules for early frontend and database work (user, 2026-11-29):
- Fixtures are labelled `DEV FIXTURE: not real data` (AgentRules §6.4) and are never shown as real measurements, model results or accuracy.
- Fixtures don't satisfy integration criteria. Provisional fixture inputs don't finalize a contract.
- No statistical thresholds or warning calculations in the frontend beyond the agreed contracts; no competing backend; no mock server where local fixtures suffice.
- Later-milestone features aren't exposed (no Saved Areas before M3). An earlier **implementation** dependency never authorizes a task: each workstream still needs the user's authorization.
- No migrations are applied and Supabase isn't accessed without authorization; credential rotation comes first (F-18).

### 2.2 Workflow setup tasks

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| WF-01 | Dual-agent documentation and ownership configuration: AGENTS.md, CLAUDE.md, AgentRules §6, plan ownership, TRD §15 registry, tracker, `.ai-context` | Claude | P0 | P0-07 | M | **done**: approved by the user 2026-11-28 (PA-00…PA-07 applied) |
| WF-02 | Authorize a commit of the WF-01 documentation on `master` (baseline `cc3e9bd` already exists) | User | P0 | WF-01 | S | **done**: `cfe23da` (2026-11-28) |
| WF-03 | Authorize and run the worktree setup (§2.5) | User (Claude runs the commands once authorized) | P0 | WF-02 | S | **done**: both worktrees created from `cfe23da` (2026-11-28) |
| WF-04 | Dataset and environment isolation: raw data read-only from the integration workspace; artifacts per worktree; user places `.env` files per agent (§2.5) | User (credential placement); Claude (configuration plan) | P0 | WF-03 | S | **done**: credential-free; `ml/.env` raw-data path only (2026-11-28) |
| WF-05 | Initial context synchronization: Codex reads AGENTS.md, AgentRules §6, this plan and STATE, and acknowledges via HANDOFF | Joint: coordinator Claude; Codex acknowledges | P0 | WF-03 | S | **done**: Codex review returned FAIL (one blocking finding); reconciled 2026-11-28 (§2.7). Codex has not re-reviewed the corrections |
| WF-06 | Initial task assignment: M1A-01 → Claude; REC-01/02 and BW-R1/R2 → Codex; claims recorded in STATE | User approves; Claude records | P0 | WF-04, WF-05 | S | **done**: approved by the user 2026-11-28 |

### 2.3 Contract readiness tasks (registry: TRD §15)

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| CT-01 | Agree the publication tables and transaction contract (observation and ingestion tables are agreed under CT-10) | Joint: coordinator Codex (DDL); Claude (publication semantics) | P0 | M1A gate (drafting, PA-06); agreement: Claude agreement + user approval | S | todo |
| CT-10 | Agree the observation and ingestion table contract: stations, aliases, areas, snapshots, runs, readings, daily levels, refresh status (split from CT-01; independent of ML semantics) | Joint: coordinator Codex (DDL); Claude (ingestion semantics) | P0 | DB-01 | S | todo |
| CT-02 | Agree the public read model | Codex | P0 | CT-01 | S | todo |
| CT-03 | Agree the status vocabulary and evidence contract | Claude | P0 | M1A gate (drafting, PA-06); agreement: Codex agreement + user approval | S | todo |
| CT-04 | Specify and agree the offline JSON snapshot | Claude | P0 | CT-02 | S | todo |
| CT-05 | Agree the model publication fields | Claude | P0 | M1B-03 | S | todo |
| CT-06 | Agree the borewell L1 math and reference vectors | Claude | P1 | M2-01 | S | todo |
| CT-07 | Agree the action catalog schema, shared vectors and evaluator semantics; the versioned shared vectors are delivered at agreement | Claude | P1 | M1C gate | S | todo |
| CT-08 | Agree the exploitation layer data contract | Joint: coordinator Codex; Claude (ingested values) | P1 | M1C gate | S | todo |
| CT-09 | Agree the alerts and personalization contract | Joint: coordinator Codex; Claude (writer) | P2 | M2 gate | S | todo |

Each contract becomes `agreed` only after both agents agree it and the user approves it (AgentRules §6.4).

### 2.4 Dependency amendments (**approved by the user 2026-11-28; in effect**, subject to the mandatory gates, approved scope and independent Codex review)

*PA-00…PA-07 are kept as approved history. Their references to independent review are superseded by PA-08.*

| ID | Existing dependency | Proposed dependency | Reason | Effect on verification |
| --- | --- | --- | --- | --- |
| PA-00 | M1A-01 ← P0-07; research ← P0-07 | Also ← WF-06 | Agents start only after workspaces and assignments exist | None |
| PA-01 | M1C-03, M1C-05, M1C-06 ← M1C-02; M1C-04 ← M1C-03; M1C-07b ← M1C-03 | **Component implementation** ← M1B gate + CT-02, CT-03, CT-05 agreed, using labelled dev fixtures. **Real-data integration** ← M1C-01 applied + M1C-02 publishing | Codex can build the UI while the pipeline is built | None: the M1C gate still requires the real backend and database; fixtures never count |
| PA-02 | M1C-02 ← M1C-01 | **Implementation** ← M1B gate + CT-01 agreed (develop and unit-test with `--dry-run`). **DB integration tests** (T-PUB-B, T-R06-B, T-R07) ← M1C-01 applied | Pipeline and migrations proceed in parallel against one agreed contract | None: integration tests still run against the applied schema |
| PA-03 | M1C-01 ← M1B gate | ← M1B gate + CT-01 and CT-02 agreed | The DDL must match the agreed contract (tightening) | None |
| PA-04 | M2B-03 ← M2B-01, M2B-02; M2B-05 ← M2B-03 | **Implementation** ← M2 gate + CT-05, CT-06 agreed, using reference vectors. **Real-data check** ← M2B-01 | The TS calculation can be built from the math contract | None: T-BW must also pass on published quantiles |
| PA-05 | M2-12 ← M2-11a, M2-11b, M2-05 | **Implementation** ← CT-07 agreed + M2-11b + M2-05, using catalog vectors. **Real issued actions** ← M2-11a | UI built from the catalog contract | None |
| PA-06 | (new) CT-01…CT-05 drafting | Drafting (documentation only) may start after the M1A gate; agreement needs review and user approval | Contracts are ready when M1C starts | None: no implementation starts early |
| PA-07 | SIM-01 ← M2B-03, M2-01 | ← M2 gate + CT-06 agreed + M2-01 | The simulator needs the L1 physics contract, not Codex's TypeScript code; removes an unnecessary cross-agent implementation dependency | None |
| PA-08 | Tasks, completion and gates require review by the other agent (user, 2026-11-29) | Owner's tests and verification; user approves gates. Independent review only on user request | Both agents implement at the same time | Every technical, security and integration test is retained |
| PA-09 | M1C-03…06, M2-04a, M2-05, M2-07, M2B-02, M2B-03, M2B-04, M3-02, M3-04b wait for gates or the other agent's code | New foundation tasks FE-01…07 start now; the listed tasks separate **impl**, **contract** and **integration** dependencies. Scaffold, tokens, shell and map move from M1C-03 to FE-01…04; presentation parts of M1C-04…06 move to FE-05, FE-06 | Removes idle time | Real-data integration and milestone gates unchanged |
| PA-10 | PA-06: contract drafting after the M1A gate | Observation and ingestion contract CT-10 (split from CT-01) may be drafted now; other drafting as before | CT-10 doesn't depend on ML semantics | Agreement still needs both agents and the user |
| PA-11 | M1C-01 ← M1B gate + CT-01, CT-02 | New DB-01 (preparation) and DB-02 (author observation migrations). M1C-01 authoring ← DB-02 + CT-01, CT-02; **applying** ← M1B gate + rotation (S-00) | Database authoring can precede the pipeline | Migrations are applied under the same conditions as before |

### 2.5 Worktree and synchronization plan (set up 2026-11-28, WF-02…WF-04)

Prerequisite: the baseline commit `cc3e9bd` exists. The WF-01 doc changes need a WF-02 commit first, so both worktrees start from the same approved docs.

1. **Integration workspace:**
   - `D:\Projects\Datanyx'26` on `master`. It holds reviewed, integrated work and the **authoritative** `.ai-context/*` and `docs/TRACKER.md`.
   - Both agents read and write those files **at this path** (single-writer rules, AgentRules §6.3).
   - Nobody codes directly on `master`.
2. **Worktrees** (run from the integration workspace after WF-03 is authorized):
   - `git worktree add -b claude/implementation "D:\Projects\HydroPulse-Claude" master`
   - `git worktree add -b codex/implementation "D:\Projects\HydroPulse-Codex" master`
   
   Claude Code opens `HydroPulse-Claude`; Codex opens `HydroPulse-Codex`.
3. **Datasets:**
   - `ml/data/` is Git-ignored, so new worktrees start without it. Raw CSVs stay **only** in the integration workspace (`ml/data/raw/`).
   - Claude's code reads them **read-only** through an environment variable `HYDROPULSE_RAW_DIR` (default `ml/data/raw`) pointing to that folder. No copies, no symlinks or junctions.
   - **Original datasets are never modified** (user decision 2026-11-28):
     - files under `HYDROPULSE_RAW_DIR` are opened read-only;
     - encoding repair and cleaning happen in memory;
     - nothing there is written, overwritten, renamed or deleted;
     - enforced by T-RAW-RO.
   - **Future downloads** (M1C onwards) go to a separate, configurable `HYDROPULSE_DOWNLOAD_DIR`:
     - proposed default `ml/data/downloads/` in Claude's worktree, Git-ignored by `/ml/data/*`;
     - snapshots there are checksum-verified, versioned (`<resource_id>/<YYYYMMDD>_<md5>.csv`) and immutable;
     - an existing snapshot is never overwritten (TRD §4);
     - the final configuration is decided in **M1C-00**, before M1C-02. The directory isn't created until then.
   - Generated artifacts go to each worktree's own `ml/artifacts/`.
   - Codex needs no raw data. It receives specific artifacts (offline JSON, evaluation summaries) through a handoff naming the path and commit.
4. **Environment files** (placed by the user; agents never copy secrets). **No Supabase credentials are placed in either worktree at setup** (user instruction, 2026-11-28). M1A, M1B and all fixture-based implementation run without them:
   - Claude worktree: at setup only a non-secret `ml/.env` with `HYDROPULSE_RAW_DIR` (Git-ignored by `**/.env`). `HYDROPULSE_DOWNLOAD_DIR` is added only after M1C-00 is approved. `backend/.env` (pooler URL, secret key) only when M1C DB integration is authorized.
   - Codex worktree: nothing at setup. `frontend/.env.local` (URL, publishable key, MapTiler key) and `db/.env` (DB URL for migrations) only when M1C-01 or real-data integration is authorized.
   - Credentials that were shared in chat remain a risk until rotated. The user waived rotation (S-00); giving the same secret to two worktrees widens exposure. Recorded as a security condition at the M1C gate.
5. **Synchronization:** verified work is committed on the agent's branch (with authorization). At an **integration checkpoint**, the user authorizes merging into `master`, and each agent then merges `master` into its branch before starting dependent work. No rebases without authorization. Each owner resolves conflicts in its own files. Shared-doc edits happen only in the integration workspace, so branches never carry competing trackers.

### 2.6 Dependency graphs

Legend: **solid** = dependency in effect (PA-00…PA-07 applied); **dashed** = optional for the gate. Edge labels: *impl* (needed to implement), *contract* (agreed interface needed for compatibility), *integration* / *real-data* (needed to verify, not to implement). An unlabelled edge is an implementation dependency. Colours: blue Claude · green Codex · yellow Joint · grey User or external provider · hexagon = gate (user approval).

**M0–M1C** (task level):

```mermaid
flowchart TB
  classDef claude fill:#dbeafe,stroke:#1d4ed8,color:#111;
  classDef codex fill:#dcfce7,stroke:#15803d,color:#111;
  classDef joint fill:#fef9c3,stroke:#a16207,color:#111;
  classDef user fill:#f3f4f6,stroke:#6b7280,color:#111;
  classDef gate fill:#fde68a,stroke:#92400e,color:#111;

  P007[P0-07 approval, done]:::user --> WF01[WF-01 docs]:::claude --> WF02[WF-02 commit auth]:::user --> WF03[WF-03 worktrees]:::user
  WF03 --> WF04[WF-04 data + env]:::user
  WF03 --> WF05[WF-05 context sync]:::joint
  WF04 --> WF06[WF-06 assignment]:::user
  WF05 --> WF06

  P007 --> A01
  WF06 --> A01
  P007 --> REC[REC-01/02, BW-R1/R2 research]:::codex
  WF06 --> REC
  A01[M1A-01 loader + identity]:::claude --> A02[M1A-02 validation]:::claude --> A03[M1A-03 daily series]:::claude --> A04[M1A-04 audit]:::claude --> A05[M1A-05 thresholds]:::claude
  A01 --> TL[T-LOCAL]:::claude
  A01 --> TRR[T-RAW-RO]:::claude
  A03 --> TD[T-DATA]:::claude
  A05 --> GA{{Gate M1A: user}}:::gate
  TL --> GA
  TRR --> GA
  TD --> GA

  GA --> B01[M1B-01 features]:::claude --> B02[M1B-02 benchmarks]:::claude --> B03[M1B-03 backtest]:::claude --> B04[M1B-04 intervals]:::claude
  B01 --> B05[M1B-05 Watch logic]:::claude
  B04 --> B06[M1B-06 evidence + warning eval]:::claude
  B05 --> B06 --> B07[M1B-07 report]:::claude
  B06 --> TML[T-ML]:::claude
  B07 --> GB{{Gate M1B: user}}:::gate
  TML --> GB
  GA -->|drafting| CT01[CT-01 publication contract]:::joint
  CT01 --> CT02[CT-02 read model]:::codex --> CT04[CT-04 offline JSON]:::claude
  GA -->|drafting| CT03[CT-03 status and evidence]:::claude
  B03 --> CT05[CT-05 model fields]:::claude

  WF06 --> FE01[FE-01 foundation]:::codex --> FE02[FE-02 design system]:::codex --> FE03[FE-03 shell]:::codex
  FE02 & FE03 --> FE04[FE-04 map]:::codex
  FE02 & FE03 --> FE05[FE-05 info components]:::codex
  FE02 & FE03 --> FE06[FE-06 history + report]:::codex
  FE04 & FE05 & FE06 --> FE07[FE-07 verification]:::codex
  WF06 --> DB01[DB-01 database preparation]:::codex
  DB01 --> CT10[CT-10 observation tables contract]:::joint
  CT10 -->|contract| DB02[DB-02 observation migrations]:::codex
  DB01 --> DB02
  DB02 --> C01[M1C-01 migrations + RLS]:::codex
  CT01 -->|contract| C01
  CT02 -->|contract| C01
  GB -->|integration| C01
  S00[S-00 credential rotation]:::user -->|integration| C01
  C01 -->|DB integration| C02[M1C-02 pipeline publish]:::claude
  GB -->|impl| C02
  GB --> C00[M1C-00 download dir config]:::claude
  C00 -->|impl| C02
  CT01 -->|impl| C02
  C03[M1C-03 live map data]:::codex --> C04[M1C-04 details data]:::codex
  C05[M1C-05 history data]:::codex
  C06[M1C-06 Report Card data]:::codex
  FE04 -->|impl| C03
  FE05 -->|impl| C04
  FE06 -->|impl| C05 & C06
  CT02 & CT03 & CT05 -->|contract| C03 & C04 & C05 & C06 & C07b
  C02 -->|real-data integration| C03 & C04 & C05 & C06
  C01 -->|real-data integration| C03 & C04 & C05 & C06
  C02 --> C07a[M1C-07a offline export]:::claude
  CT04 --> C07a
  C03 --> C07b[M1C-07b offline UI]:::codex
  CT04 --> C07b
  C07a --> C07v[M1C-07v joint verify]:::joint
  C07b --> C07v
  C01 --> TA1[T-AUTH-1]:::codex
  C01 --> TPD[T-PUB-D]:::codex
  C01 & C02 --> TPB[T-PUB-B]:::claude
  C01 & C02 --> TR7[T-R07]:::claude
  C01 & C02 --> TR6B[T-R06-B]:::claude
  C01 --> TR6D[T-R06-D]:::codex
  C04 --> TR6D
  C02 --> S05[S-05 runbook]:::claude
  FE07 & C04 & C05 & C06 & C07v & TA1 & TPD & TPB & TR7 & TR6B & TR6D --> GC{{Gate M1C: both agents' test results + user}}:::gate
```

**M2–M3** (task level):

```mermaid
flowchart TB
  classDef claude fill:#dbeafe,stroke:#1d4ed8,color:#111;
  classDef codex fill:#dcfce7,stroke:#15803d,color:#111;
  classDef joint fill:#fef9c3,stroke:#a16207,color:#111;
  classDef user fill:#f3f4f6,stroke:#6b7280,color:#111;
  classDef gate fill:#fde68a,stroke:#92400e,color:#111;

  GC{{Gate M1C}}:::gate --> M201[M2-01 pilot qualification]:::claude --> M202[M2-02 model scope]:::claude --> M203[M2-03 multi-station + scheduler]:::claude
  M201 --> M203
  M201 --> M210[M2-10 L0 stress]:::claude
  GC --> CT07[CT-07 catalog contract]:::claude --> M211b[M2-11b catalog tables]:::codex
  GC --> M211b
  M210 --> M211a[M2-11a catalog + Python evaluator]:::claude
  M211b --> M211a
  CT07 --> M211a
  M211a --> TACT1[T-ACT-1]:::claude
  FE03[FE-03 shell]:::codex -->|impl| M204a
  FE04[FE-04 map]:::codex -->|impl| M204a
  CT02[CT-02 read model]:::codex -->|contract| M204a
  GC -->|integration| M204a[M2-04a station search]:::codex --> M204b[M2-04b MapTiler, optional]:::codex
  S03[S-03 MapTiler key, external]:::user --> M204b
  GC -->|integration| M205[M2-05 ranked list]:::codex
  FE03 & FE05[FE-05 info components]:::codex -->|impl| M205
  CT02 & CT03[CT-03 status and evidence]:::claude -->|contract| M205
  M204a --> M208[M2-08 a11y + responsive]:::codex
  M205 --> M208 --> M209[M2-09 Playwright]:::codex
  M202 -->|integration| M207[M2-07 Report Card v2]:::codex
  FE06[FE-06 history + report]:::codex -->|impl| M207
  CT05b -->|contract| M207
  GC --> CT08[CT-08 exploitation contract]:::joint
  CT08 --> M206a[M2-06a data ingest]:::claude
  GC --> M206a
  GC --> M206b
  CT08 --> M206b[M2-06b layer + table]:::codex
  M211a -->|real issued actions| M212[M2-12 actions UI]:::codex
  CT07 & M211b & M205 -->|impl| M212
  M203 & M206a & M206b & M207 & M209 & M212 & TACT1 --> V01[V-01 joint verification]:::joint --> GM2{{Gate M2}}:::gate
  M204b -.optional, fallback M2-04a.-> V01

  GM2 --> M2B01[M2B-01 quantiles + reliability]:::claude
  GM2 -->|integration| M2B02[M2B-02 borewell form]:::codex
  FE05 -->|impl| M2B02
  CT06 -->|contract| M2B02
  M201 --> CT06[CT-06 L1 math contract]:::claude
  CT05b[CT-05 model fields]:::claude
  M2B01 -->|real-data check| M2B03[M2B-03 TS L1]:::codex
  GM2 & CT05b & CT06 & M2B02 -->|impl| M2B03
  M2B03 --> M2B04[M2B-04 TS society evaluator]:::codex
  CT07 -->|contract| M2B04
  M211a -->|integration| M2B04
  M2B03 --> M2B05[M2B-05 result UI]:::codex
  M2B03 --> TBW[T-BW]:::codex
  M2B01 --> TBW
  SIM02 & M207 --> SIM02B[SIM-02b Report Card section]:::codex
  M2B04 --> TACT2[T-ACT-2]:::codex
  CT06 --> SIM01[SIM-01 simulator]:::claude
  GM2 --> SIM01
  M201 --> SIM01
  SIM01 --> SIM02[SIM-02 L2 demo]:::claude --> TSIM[T-SIM]:::claude
  M2B04 & M2B05 & TBW & TACT2 & TSIM & SIM02B --> GM2B{{Gate M2B}}:::gate

  GM2 --> CT09[CT-09 alerts contract]:::joint
  FE03 -->|impl| M302 & M304b
  CT09 -->|contract| M302
  CT09 --> M301
  CT09 --> M306
  GM2 --> M301[M3-01 migrations]:::codex --> M302[M3-02 OTP + Saved Areas UI]:::codex --> M303[M3-03 live SMS]:::joint
  S02[S-02 Twilio Verify, external]:::user --> M303
  M301 --> M304a[M3-04a WhatsApp backend]:::claude
  S04[S-04 WhatsApp sandbox, external]:::user --> M304a
  CT09 --> M304a
  M301 --> M304b[M3-04b consent + status UI]:::codex
  CT09 --> M304b
  M301 --> M305[M3-05 deletion processing]:::claude
  M301 --> M306[M3-06 borewell profiles + RLS]:::codex
  GM2B --> M306
  M304a --> M307[M3-07 L1 band in alert]:::claude
  M306 --> M307
  M301 --> TA2a[T-AUTH-2a]:::codex
  M306 --> TA2a
  M304a --> TA2b[T-AUTH-2b]:::claude
  M302 & M304b & M305 & TA2a & TA2b --> GM3{{Gate M3}}:::gate
  M307 -.optional for gate.-> GM3
  M303 -.optional for gate.-> GM3
```

### 2.7 WF-05 review findings register

*Historical record, kept unchanged. Since 2026-11-29 (PA-08), "(review: …)" entries below no longer assign any review; findings, owners and deadlines stand.*

Codex's WF-05 verdict was **FAIL**, with one immediate blocking finding (F-01). The user accepted the findings on 2026-11-28. The full review text isn't stored in the repository; this register records the findings as the user relayed them. **Codex has not yet reviewed these corrections.**

| ID | Finding | Resolution | Owner | Affects | Resolve by |
| --- | --- | --- | --- | --- | --- |
| F-01 (blocking) | REC-01 requires Codex to edit `docs/ActionSources.md` without an ownership exception | **Applied:** exception granted (AGENTS rule 5, AgentRules §6.1) | Claude (record) | REC-01, REC-02, BW-R1, BW-R2 | Done |
| F-02 | PA-01: real frontend verification needs applied migrations and a real publication | **Applied:** integration dependencies and M1C gate text | Codex | M1C-03…06 | M1C gate |
| F-03 | PA-02: credential-free pipeline development and dry-run permissions are undefined | Deferred | Claude | CT-01, M1C-02 | Before M1C-02 starts |
| F-04 | PA-03: CT-01, CT-02, CT-03 and CT-05 requirements overlap | Deferred | Codex + Claude | CT-01/02/03/05, M1C-01 | Before M1C-01 |
| F-05 | PA-04: published quantiles must be verified before T-BW and M2B close | **Applied:** T-BW depends on M2B-01; M2B gate text | Codex | T-BW, M2B gate | M2B gate |
| F-06 | PA-05: versioned shared vectors at CT-07 agreement; real issued actions in V-01 | **Applied:** CT-07 and V-01 text | Claude (vectors); Joint (V-01) | CT-07, V-01 | CT-07; M2 gate |
| F-07 | PA-06: drafting vs agreement prerequisites; CT-03 and CT-05 dependencies are inconsistent | Deferred; must not create circular dependencies | Claude | CT-01, CT-03, CT-05, M1B-05 | Drafting after the M1A gate; resolved before M1B-05 |
| F-08 | PA-07: SIM-01 needs the M2 gate stated | **Applied** | Claude | SIM-01 | Done |
| F-09 | CT-01/02: SQL types, nullability, publication membership, public row shapes, private snapshot path semantics, provenance grants, retention, training-unavailable Report Card entries | Deferred | Codex (DDL, row shapes) + Claude (publication semantics) | CT-01, CT-02, Schema | Before M1C-01 |
| F-10 | CT-03/05: status semantics, unavailable states, evidence rounding, forecast fields, model dependencies | Deferred | Claude (review: Codex) | CT-03, CT-05 | CT-03 before M1B-05; CT-05 before M1C |
| F-11 | CT-04: versioned offline JSON and producer-to-frontend transfer procedure | Deferred | Claude (review: Codex) | CT-04, M1C-07a/b | Before M1C-07a |
| F-12 | CT-06: exceedance probability, quantile interpolation, tails, ties, missing inputs, reference vectors | Deferred | Claude (review: Codex) | CT-06, M2B-03 | CT-06 agreement |
| F-13 | CT-07/08: shared Action Planner vectors; exploitation geometry, licensing, assessment year, unavailable states | Deferred | Claude (CT-07); Codex + Claude (CT-08) | CT-07, CT-08 | Before M2-06a/b and M2-11a/b |
| F-14 | CT-09: agreement before M3 migrations; consent, deletion RPC, owner-only RLS, private-field denial tests | **Applied:** M3-01 and M3-06 depend on CT-09. Content deferred | Codex (DDL, tests) + Claude (writer) | CT-09, M3-01, M3-06, T-AUTH-2a | Before M3-01 |
| F-15 | SIM-02's frontend Report Card representation is unassigned | **Applied:** new task SIM-02b (Codex) | Codex | SIM-02b | M2B gate |
| F-16 | M3-07's optional dependency is drawn as required | **Applied:** dashed gate edge | Claude | M3-07 | Done |
| F-17 | Schema.md amendments must go through Codex | **Standing rule:** Claude proposes via handoff, including M1A-05 and the `repair_encoding` example in Schema §3.1 | Codex | Schema.md | Each amendment |
| F-18 | Credential-rotation statements are inconsistent (PRD, TRD, plan, S-00 waiver) | Deferred. **Rotation remains a security requirement**; not performed now | Claude (docs) + User (rotation) | PRD, TRD §10, S-00, M1C-01 | Before M1C database access |
| F-19 | Stale tracker and setup labels | **Applied** | Claude | Tracker, plan | Done |
| F-20 | T-LOCAL and T-RAW-RO must cover the full run | **Retained** | Claude (review: Codex) | M1A gate | M1A gate |

## 3. Task list

### M0: Phase 0

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| P0-01 | Audit context docs; record decisions | Claude | P0 | none | S | done |
| P0-02 | Verify NWDP access; download and profile the 2026 file | Claude | P0 | none | M | done |
| P0-03 | Draft the eight Phase 0 docs | Claude | P0 | P0-01 | L | done |
| P0-04 | Cross-review the docs | Claude | P0 | P0-03 | S | done |
| P0-05 | Download and audit the 2021–2025 file (continuity, seasonal years) | Claude | P0 | P0-02 | M | done (throwaway scripts; reproduced in M1A-04) |
| P0-06 | Propose the M1 station and candidate pilot | Claude | P0 | P0-05 | S | done (Bachupally provisional) |
| P0-08 | Apply the first external audit corrections (C01–C07, ML, schema, flows, plan) | Claude | P0 | P0-04 | L | done (revision 2) |
| P0-10 | Apply the second external audit corrections (R01–R07 and refinements) | Claude | P0 | P0-08 | L | done (revision 3) |
| P0-09 | Verify the organizer's judging criteria and submission requirements; if unavailable, record the limitation without inventing requirements | User | P0 | none | S | blocked (user / organizers) |
| P0-07 | User approval (revision 4) | User | P0 | P0-10 | S | **done** (2026-11-28) |

### Setup

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| S-00 | **Rotate the Supabase DB password and secret key** (shared in chat); the user edits `backend/.env` directly. **Urgent**, but it blocks only operations using those credentials (M1C-01 onward), not Phase 0 approval or M1A–M1B. Done = user confirmation + M1C-01 login with the new password + old secret key rejected. | User | P0 | none | S | waived 2026-11-28; **rotation remains a security requirement** to resolve before M1C database access (F-18). **2026-11-29 (G6): required before any live database access; the waiver no longer applies** |
| S-01 | Supabase Session pooler string in `backend/.env`; TCP reachability | User | P0 | none | S | done (login test pending at M1C-01) |
| S-02 | Switch Supabase phone provider to Twilio Verify (trial); add your number as a verified caller ID; add Supabase test numbers | User | P2 | none | S | todo (user, before M3) |
| S-03 | MapTiler key, restricted to localhost, in `frontend/.env.local` (optional; station search is the fallback) | User | P1 | none | S | todo (user, before M2-04b) |
| S-04 | WhatsApp sandbox join; `TWILIO_*` in `backend/.env` | User | P2 | none | S | todo (user, before M3-04a) |
| S-05 | `docs/Runbook.md`: env var names, setup, initial import, scheduler, recovery, rollback | Claude | P1 | M1C-02 | S | todo |
| G-01 | Authorized **baseline commit** of Phase 0 docs, then commits at each gate (only with user authorization) | User | P0 | P0-07 | S | **done**: baseline commit `cc3e9bd` (2026-11-28); later commits at gates with authorization |

### Research track (secondary for Codex since 2026-11-29: when a task needs it, when blocked, or on user request; read-only, no code)

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| REC-01 | Collect and verify the Action Planner sources: CGWB artificial recharge manual and Master Plan 2020; GHMC/HMWSSB rainwater-harvesting rules; Telangana WALTA Act 2002 and rules; HMWSSB treated-water tanker service. Record title, publisher, year, URL and the exact clause used for each action in `docs/ActionSources.md` (ownership exception: Codex maintains it for research evidence, sources, citations, access limitations and proposed thresholds; Claude checks the cited evidence before using it in ML, backend or recommendation rules) | Codex | P1 | P0-07, WF-06 | M | **assigned to Codex** (WF-06); **partial**: pass 1 done 2026-11-28 ([ActionSources.md](ActionSources.md)); primary PDFs pending user download |
| REC-02 | Verify a citable IMD normal annual rainfall for Hyderabad and the runoff and efficiency coefficients for the harvesting volume | Codex | P1 | P0-07, WF-06 | S | **assigned to Codex** (WF-06); **partial**: no IMD figure readable; harvesting volume stays hidden |
| BW-R1 | Check the CGWB exploratory-well annexure and the TGRAC well layer: access, terms, and whether they give local water-struck/fracture depths and yields usable as **context** in the Borewell check | Codex | P2 | P0-07, WF-06 | S | assigned to Codex (WF-06); todo |
| BW-R2 | Check the HMWSSB tanker dataset: date and section coverage, and whether it could serve as tagged proxy labels for L2 (M4) | Codex | P2 | P0-07, WF-06 | S | assigned to Codex (WF-06); todo |

### Frontend foundation and database preparation (Codex; parallel to M1A–M1B)

Authorized by the user 2026-11-29 (FE-01…FE-07, DB-01). Fixtures only; no Supabase client, no database access. Dependencies: *impl* only unless marked.

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FE-01 | Project foundation in `frontend/`: React + Vite + TypeScript, approved structure, essential dependencies of the TRD §2 stack, build and dev configuration, Vitest + Testing Library (traces to M1C-03) | Codex | P0 | WF-06 | M | todo |
| FE-02 | Design system per Design.md: tokens, Inter typography, spacing and layout, buttons, inputs, cards, status chips, evidence-quality meter, banners (traces to M1C-03, M1C-04) | Codex | P0 | FE-01 | M | todo |
| FE-03 | Application shell: responsive layout, desktop top bar and phone tab bar, Map/History/Report Card routes and URL state, loading, empty and error states; three tabs only (traces to M1C-03) | Codex | P0 | FE-02 | M | todo |
| FE-04 | Map foundation: MapLibre + OpenFreeMap with attribution, controls, positioning, warning legend, exploitation legend component, station marker components, interaction basics, on labelled fixtures (traces to M1C-03) *(G7, 2026-11-29: Leaflet + OpenStreetMap retained for now)* | Codex | P0 | FE-02, FE-03 | M | todo |
| FE-05 | Presentation components on provisional fixture inputs: desktop details panel, phone bottom sheet, warning status and severity, evidence quality, measurement and freshness information, day-14 endpoint, unavailable states (traces to M1C-04) | Codex | P0 | FE-02, FE-03 | M | todo |
| FE-06 | History and Report Card foundations: layouts, depth chart with gaps, accessible table, metric components, passed, failed and unavailable states, on labelled fixtures; no example accuracy shown as a result (traces to M1C-05, M1C-06) | Codex | P0 | FE-02, FE-03 | M | todo |
| FE-07 | Foundation verification: clean build, component tests, 360 px and 1440 px, keyboard and focus behaviour, loading/empty/error states, runs without any ML output or database. Report and stop | Codex | P0 | FE-04, FE-05, FE-06 | S | todo |
| DB-01 | Database preparation from approved Schema.md and TRD.md, under `db/`: migration sequence, per-table dependency map (ML-independent vs ML-dependent), test plan (integrity, RLS, publication, rollback), draft of CT-10. No migration applied, no database access | Codex | P0 | WF-06 | M | todo |
| DB-02 | Author the observation and ingestion migrations and their tests (not applied) (traces to M1C-01) | Codex | P0 | impl: DB-01; contract: CT-10 | M | todo |

### M1A: data feasibility (Bachupally)

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M1A-01 | `ml`: CSV loader (chunked, encoding repair), canonical station identity (Schema §3.1), alias seeding. **Raw-data protection:** open the original datasets under `HYDROPULSE_RAW_DIR` in read-only mode; do encoding repair and cleaning in memory only; never write, overwrite, rename, delete or otherwise modify any file under `HYDROPULSE_RAW_DIR`; write all generated outputs to the designated artifact directory (`ml/artifacts/`) | Claude | P0 | P0-07, WF-06 | **done**: `d302a22`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| M1A-02 | Two-tier validation and duplicate handling with counts (TRD §5.1) | Claude | P0 | M1A-01 | **done**: `05fd552`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| M1A-03 | Daily medians, staleness, gap and monthly-coverage statistics | Claude | P0 | M1A-02 | **done**: `87513e8`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| M1A-04 | Bachupally audit artifacts in `ml/artifacts/audit/`: full-series plot, monthly coverage, longest gaps, flagged readings list, validation of the 74.5 m depth against its own history, conflicting duplicates, 00/06/12/18 alignment check (IST assumption), training rows with and without the optional long lags, observed-window completeness distribution | Claude | P0 | M1A-03 | **done**: `b9845c3`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| M1A-05 | Confirm or adjust the suspect thresholds, `min_training_rows` and the long-lag choice; update TRD/Schema and tracker | Claude | P0 | M1A-04 | **done**: `a4f8563`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| T-DATA | Unit tests: identity (incl. distinct IDs for same-name stations), sign flip, tiers, duplicates, daily median, no-valid-reading station | Claude | P0 | M1A-03 | **done**: `87513e8`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| T-LOCAL | R01: local-only mode opens no network or database connection (socket guard) and initializes no Supabase client | Claude | P0 | M1A-01 | **done**: `b9845c3`, integrated `cd3d807` (M1A gate approved 2026-11-29) |
| T-RAW-RO | **Mandatory M1A gate test.** Raw-dataset protection. (a) Record the MD5, size and modification time of every original file under `HYDROPULSE_RAW_DIR` before and after the full local processing run; fail if any of them changes. (b) A write guard fails on any write operation inside the raw directory: a Python audit hook on `open` in write, append, create or update mode, and on `os.rename`/`replace`/`remove`/`unlink`/`mkdir`/`rmdir` and `shutil` copy or move targets. (c) All outputs land under `ml/artifacts/`. Guard unit tests may use small temporary test files; check (a) runs against the real originals, read-only. Stays in the suite for every later local run | Claude | P0 | M1A-01 | **done**: `b9845c3`, integrated `cd3d807` (M1A gate approved 2026-11-29) |

### M1B: ML proof of concept (Bachupally only)

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M1B-01 | Feature builder with an explicit `as_of` cutoff; leakage guard | Claude | P0 | M1A gate | S | tests-passed-local: `2efed36`; accepted (G1); not integrated |
| M1B-02 | Benchmarks: persistence, same period last year | Claude | P0 | M1B-01 | S | tests-passed-local: `2efed36`; accepted (G1); not integrated |
| M1B-03 | Rolling-origin XGBoost backtest with **purged period boundaries** (R04): dev-only tuning then frozen config, evaluation-period metrics, actual non-overlapping window count, block bootstrap, gate, near-zero-persistence and implausible-output handling; model identity per Schema §3.9 | Claude | P0 | M1B-02 | L | tests-passed-local: `2ea8734`; release gate result **failed** (valid outcome); accepted (G1); not integrated |
| M1B-04 | Calibration-period interval; evaluation-period coverage check | Claude | P0 | M1B-03 | S | tests-passed-local: `2ea8734`; interval unavailable (28 < 30); accepted (G1); not integrated |
| M1B-05 | Watch logic: baseline ±2 days with same-duration reference, observed completeness, seasonal references (t0 and t0+14), mid-rank percentile, minimum decline, small-sample severity cap, decision table | Claude | P0 | M1B-01 | M | tests-passed-local: `4cb0194`; built from TRD §5.3 with CT-03 still draft; accepted (G1); not integrated |
| M1B-06 | Evidence-quality scores (R02 formulas, rounding, bands, ranking); historical warning evaluation per TRD §5.3.6 | Claude | P0 | M1B-04, M1B-05 | M | tests-passed-local: `4cb0194`; accepted (G1); not integrated |
| M1B-07 | Evaluation report (JSON + Markdown summary + plots) with model version ID, reference-sample sizes and severity-cap effect; review with the user | Claude | P0 | M1B-06 | S | reviewed by the user; **accepted 2026-11-29 (G1) with a failed release gate**; not integrated |
| T-ML | Tests: **R04** leakage at every cutoff and period-boundary purging (no dev target after 2025-03-31, no calibration target after 2025-12-31, selection reads dev only, intervals read calibration only, gate reads evaluation only); decision-table rows; percentile ties and year-wrap; **R02** evidence formulas, rounding and band edges, ranking ties; gate with near-zero persistence; **R03** reproducibility (same seed → same ID; two single-station models on the same files → different IDs) | Claude | P0 | M1B-06 | M | passed locally: 237 tests in the full suite at `76328d6`; accepted (G1); not integrated |

### M1B-R: forecasting research (authorized 2026-11-29; Claude only; not a milestone gate)

Data foundation, rainfall verification, screening, benchmarks, rainfall value test ([M1BR-ProgressReport](M1BR-ProgressReport.md), `1336fc9`), then the authorized seasonal-residual experiment and forecast-archive research ([MB-ProgressReport](MB-ProgressReport.md)). Stops before any locked evaluation, final release thresholds or operational model change.

### MB: measured-only backend (amendment, user, 2026-11-29; Claude)

Backend implementation proceeds **without waiting for a successful forecasting model**. It publishes measured data only, with every outlook unavailable. The forecasting release gate stays **failed** and unchanged; no M1C acceptance rule, scientific rule or security condition is relaxed. These tasks carry out the credential-free part of M1C-02; its database writer stays under M1C-02 and the offline export under M1C-07a. Payload formats are drafts until their contracts are agreed.

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| MB-01 | Local orchestration: held-source selection with checksums, processing fingerprint, non-blocking lock, run records, idempotency, crash recovery, rollback | Claude | P0 | M1C-00 | M | tests-passed-local 2026-11-29: `fc65713`; not integrated |
| MB-02 | Pilot ingestion: canonical stations, readings, daily levels, source provenance, batch quality gates | Claude | P0 | MB-01 | M | tests-passed-local 2026-11-29: `fc65713`; gate thresholds still proposals |
| MB-03 | Measured-decline warnings, evidence quality, staleness, unavailable outlooks, model evaluation rows | Claude | P0 | MB-02 | M | tests-passed-local 2026-11-29: `fc65713` |
| MB-04 | Payload constraint checks, local read model and shared read-time vectors | Claude | P0 | MB-03 | S | tests-passed-local 2026-11-29: `fc65713` |
| MB-05 | Rainfall grid-cell export with provenance and limits (draft interface) | Claude | P1 | MB-02 | S | tests-passed-local 2026-11-29: `fc65713` |
| MB-06 | Weekly collection script and runbook; scheduling prepared, not activated | Claude | P1 | MB-01 | S | tests-passed-local 2026-11-29: `fc65713`, `docs/Runbook.md` |

### M1C: one station end to end

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M1C-00 | Finalize the download-directory configuration before the acquisition pipeline: the `HYDROPULSE_DOWNLOAD_DIR` location (proposed default `ml/data/downloads/` in Claude's worktree); which workspace scheduled runs use; snapshot naming, immutability and checksum rules (TRD §4); retention; Git-ignore confirmation. Recorded in DECISIONS; the directory is created only in M1C-02 | Claude (proposal); user approves | P0 | M1B gate | S | tests-passed-local 2026-11-29: shared data folder and snapshot rules (user-authorized); `5e63186` |
| M1C-01 | Core migrations (Schema §3.1–3.15 incl. `publication_models`, `model_version_snapshots`, views, grants, triggers, RLS); authoring first; then first DB login via the Session pooler, apply, storage measured | Codex | P0 | impl: DB-02; contract: CT-01, CT-02; integration (apply): M1B gate, S-00 rotation and user authorization | M | todo |
| M1C-02 | `backend/pipeline`: non-blocking lock, run row, processing fingerprint, resumable fetch + MD5 into `HYDROPULSE_DOWNLOAD_DIR` (never overwriting a snapshot; originals in `HYDROPULSE_RAW_DIR` read-only), snapshot states, batch gates, publish transaction (multiple model versions), freshness refresh, crash recovery | Claude | P0 | impl: M1B gate, M1C-00, CT-01 (`--dry-run`); DB integration: M1C-01 | L | partly done 2026-11-29: credential-free parts under MB-01…06 (`5e63186`, `fc65713`). Database writer and database tests: todo, waiting for CT-01 and CT-10 agreement, M1C-01 and database authorization |
| M1C-03 | Connect the map to real data: Supabase client, `v_current_status`, Bachupally pin and status (scaffold, tokens, shell and map moved to FE-01…04) | Codex | P0 | impl: FE-04; contract: CT-02, CT-03, CT-05; integration: M1C-01 applied, M1C-02 publishing | M | todo |
| M1C-04 | Details bound to real data: decision-table labels, stale and expiry overrides, day-14 outlook, evidence meter, freshness lines (components from FE-05) | Codex | P0 | impl: M1C-03, FE-05; contract: CT-02, CT-03, CT-05; integration: M1C-01 applied, M1C-02 publishing | M | todo |
| M1C-05 | History bound to real data: feed, chart with gaps, readings table (layout from FE-06) | Codex | P0 | impl: FE-06; contract: CT-02, CT-03, CT-05; integration: M1C-01 applied, M1C-02 publishing | M | todo |
| M1C-06 | Report Card v1 from `v_report_card` (Bachupally, pass or fail) (layout from FE-06) | Codex | P0 | impl: FE-06; contract: CT-02, CT-03, CT-05; integration: M1C-01 applied, M1C-02 publishing | S | todo |
| M1C-07a | Offline JSON export generated by the pipeline (contract CT-04) (traces to M1C-07) | Claude | P0 | M1C-02, CT-04 | S | todo |
| M1C-07b | Frontend loads and presents the labelled offline fallback when Supabase is unreachable (traces to M1C-07) | Codex | P0 | impl: M1C-03; contract: CT-04, CT-02, CT-03, CT-05 | S | todo |
| M1C-07v | Joint verification of the offline contract with Supabase unreachable (traces to M1C-07) | Joint: coordinator Claude; Codex runs the UI check | P0 | M1C-07a, M1C-07b | S | todo |
| T-PUB-B | Backend publication tests: failed fetch and failed gate keep the publication; idempotent rerun; revised reading recomputes the day; publication with several model versions; each outlook references its exact model (traces to T-PUB) | Claude | P0 | M1C-01, M1C-02 | M | todo |
| T-PUB-D | Database tests: exactly-one-current deferred trigger; append-only triggers on issued tables; outlook-model membership trigger; `rollback_publication.sql` (traces to T-PUB) | Codex | P0 | M1C-01 | M | todo |
| T-R06-B | Rollback switch never creates a publication or triggers alerts; alert-candidate selection excludes stale and expired inputs (traces to T-R06) | Claude | P0 | M1C-01, M1C-02 | S | todo |
| T-R06-D | `v_current_status` computes `input_stale`, `outlook_active`, `is_rolled_back`, `has_newer_readings` correctly; rollback script; frontend shows insufficient-data, expired-outlook, newer-readings and rollback-banner states (traces to T-R06) | Codex | P0 | M1C-01, M1C-04 | S | todo |
| T-R07 | Same MD5 after failed validation, processing or publication → reprocessed; config change → reprocessed; unchanged fingerprint → skipped with freshness refreshed; non-blocking lock exits with code 3; crash after commit → run recovered, no duplicate publication; raw-import rollback deletes bad-only readings | Claude | P0 | M1C-01, M1C-02 | M | todo |
| T-AUTH-1 | Anonymous-access tests for every public object; denial for internal tables and columns (`local_path`, `artifact_path`, errors); readings limited to pilot stations | Codex | P0 | M1C-01 | S | todo |

### M2: groundwater MVP

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M2-01 | Qualify the candidate pilot stations with the M1A checks; resolve or exclude the pending coordinate-conflict stations | Claude | P1 | M1C gate | M | todo |
| M2-02 | Per-station vs pooled XGBoost on identical cutoffs; choose on the dev period | Claude | P1 | M2-01 | M | todo |
| M2-03 | Multi-station run using the selected training scope and station-level evaluations; PowerShell wrapper; Task Scheduler Monday 06:00 IST; storage re-measured | Claude | P1 | M2-01, M2-02 | S | todo |
| M2-04a | Station-name search (no provider), Use my location, nearby-station suggestions, outside-coverage banner | Codex | P1 | impl: FE-03, FE-04; contract: CT-02; integration: M1C gate | M | todo |
| M2-04b | MapTiler place search (optional; falls back to M2-04a) | Codex | P1 | M2-04a, S-03 | S | todo |
| M2-05 | Map/List toggle with ranked, keyboard-operable list | Codex | P1 | impl: FE-03, FE-05; contract: CT-02, CT-03; integration: M1C gate | S | todo |
| M2-06a | Exploitation data: verify the CGWB/INGRES edition, geometry source and terms; parse and ingest through the pipeline (contract CT-08), or record "unavailable" (traces to M2-06) | Claude | P1 | M1C gate, CT-08 | M | todo |
| M2-06b | Exploitation layer: `exploitation_units` migration and grants; map layer, legend with assessment year, popup, explicit unavailable state (traces to M2-06) | Codex | P1 | M1C gate, CT-08 | M | todo |
| M2-07 | Report Card v2: all stations, failures, warning evaluation, unverified stations | Codex | P1 | impl: FE-06; contract: CT-05; integration: M2-02 | S | todo |
| M2-08 | Accessibility and responsive pass (360 / 1440 px, keyboard, focus, contrast, reduced motion) | Codex | P1 | M2-04a, M2-05 | M | todo |
| M2-09 | Playwright smoke test of the main flows | Codex | P1 | M2-08 | S | todo |
| M2-10 | E3 L0 area borewell stress: seasonal depth percentile (prior years only) and L0 level per station; stored on issued warnings | Claude | P1 | M2-01 | S | todo |
| M2-11a | Action catalog v1 JSON and shared vectors (`backend/config/`), loader into `action_catalog`, Python area evaluator, `issued_actions` writes, headline from the top action (traces to M2-11) | Claude | P1 | M2-10, M2-11b, CT-07 (research pass 1 suffices; unverified sources ship as "general guidance") | M | todo |
| M2-11b | `action_catalog` and `issued_actions` migrations, immutability trigger, grants (traces to M2-11) | Codex | P1 | M1C gate, CT-07 | S | todo |
| M2-12 | UI: "What to do" action cards with source chips, borewell-stress chip, "Show water-board actions" in the ranked list | Codex | P1 | impl: CT-07, M2-11b, M2-05 (catalog vectors); real issued actions: M2-11a | M | todo |
| T-ACT-1 | Python evaluator against the shared vectors; proportionality rules; citation check; issued plan reproducible from stored facts + catalog version | Claude | P1 | M2-11a | S | todo |
| V-01 | Verification checklist (§5), including real issued actions from M2-11a shown in the UI; tracker updated with results and known issues | Joint: coordinator Claude; Codex runs frontend/DB checks | P1 | M2-03, M2-06a, M2-06b, M2-07, M2-09, M2-12, T-ACT-1 (MapTiler search is optional) | S | todo |

### M2B: Borewell check and society actions

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M2B-01 | Publish `error_quantiles` per station (calibration-period day-14 errors) and the exceedance reliability report (F16) | Claude | P1 | M2 gate | S | todo |
| M2B-02 | Borewell check form, validation and browser-local storage with delete; privacy note | Codex | P1 | impl: FE-05; contract: CT-06; integration: M2 gate | M | todo |
| M2B-03 | L1 computation in TypeScript: offset, drawdown, Dc/Dy, margins, probability from quantiles, what-if day count, risk band, station-level-only mode | Codex | P1 | impl: M2B-02; contract: CT-05, CT-06; integration: M2 gate, M2B-01 | M | todo |
| M2B-04 | TypeScript society-scope evaluator using the same catalog and shared vectors; "For your society" section; harvesting volume once REC-02 is verified | Codex | P1 | impl: M2B-03; contract: CT-07; integration: M2-11a | M | todo |
| M2B-05 | Borewell result UI: depth diagram, risk chip, caveat block, accessibility at 360 px and 1440 px | Codex | P1 | M2B-03 | M | todo |
| T-BW | L1 math and band-edge tests; no-offset and unknown-drawdown cases; network guard that no request carries profile fields | Codex | P1 | M2B-03, M2B-01 (published quantiles) | S | todo |
| T-ACT-2 | TypeScript evaluator against the same shared vectors (parity with Python) | Codex | P1 | M2B-04 | S | todo |
| SIM-01 | Borewell failure simulator (TRD §5.7.7): synthetic wells from documented ranges on real station series; events per the failure definition; deterministic seed; output only in `ml/artifacts/simulated/` | Claude | P1 | M2 gate, CT-06, M2-01 | M | todo |
| SIM-02 | L2 pipeline demo on simulated logs: XGBoost classifier, leave-one-area-out, isotonic calibration, feature contributions; report data for the Report Card section (UI: SIM-02b) | Claude | P1 | SIM-01 | M | todo |
| SIM-02b | Report Card section "Simulation self-consistency, not real-world accuracy" plus "collecting real data n/30" (traces to SIM-02) | Codex | P1 | SIM-02, M2-07 | S | todo |
| T-SIM | Simulator determinism; definition compliance; isolation (no writes to user tables); real/proxy training rejects simulated rows; labels on every simulated metric | Claude | P1 | SIM-02 | S | todo |

### M3: personalization

| ID | Task | Owner | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M3-01 | Migrations: profiles (consent, deletion request), saved_areas, alert_deliveries, `v_my_alert_status`, policies | Codex | P2 | M2 gate, CT-09 | M | todo |
| M3-02 | OTP UI and Saved Areas UI, verified with Supabase test numbers (UI flow only, no SMS) | Codex | P2 | impl: FE-03; contract: CT-09; integration: M3-01 | M | todo |
| M3-03 | Live SMS OTP delivery on the Twilio Verify trial to a verified number; result recorded separately from M3-02 (optional for the gate) | Joint: coordinator Codex; User configures the provider (S-02); Claude records the result | P2 | S-02, M3-02 | S | todo |
| M3-04a | Backend WhatsApp alert step: candidate selection, pending→sent/failed/unknown state machine, Twilio sandbox send, retries (traces to M3-04) | Claude | P2 | M3-01, S-04, CT-09 | M | todo |
| M3-04b | Opt-in and consent UI; last-alert status from `v_my_alert_status` (traces to M3-04) | Codex | P2 | impl: FE-03; contract: CT-09; integration: M3-01 | S | todo |
| M3-05 | Account deletion processing in the pipeline | Claude | P2 | M3-01 | S | todo |
| M3-06 | `borewell_profiles` and `borewell_events` migrations and RLS; "Save to my account" with storage consent; failure log with separate label consent | Codex | P2 | M3-01, M2B gate, CT-09 | M | todo |
| M3-07 | WhatsApp alert includes the saved borewell's L1 band when a saved area goes on Watch (optional) | Claude | P2 | M3-04a, M3-06 | S | todo |
| T-AUTH-2a | User isolation (incl. borewell tables); **R05** column grants: own alert status visible, other users' rows invisible, `provider_message_id`/`error_code` unreadable (traces to T-AUTH-2) | Codex | P2 | M3-01, M3-06 | S | todo |
| T-AUTH-2b | Duplicate-alert crash simulation and retry tests (traces to T-AUTH-2) | Claude | P2 | M3-04a | S | todo |

### M4–M5: planned (deferred)

| ID | Task | Owner | Pri | Depends on | Status |
| --- | --- | --- | --- | --- | --- |
| M4-01 | IMD rainfall verification; rainfall features compared on identical cutoffs; adopt only if better | Claude (planned; Codex: DB + UI parts) | P3 | M2 | deferred |
| M4-02 | Weather-adjusted decline, Theil-Sen + Mann-Kendall velocity, change points | Claude (planned; Codex: DB + UI parts) | P3 | M4-01 | deferred |
| M4-03 | Validated days-to-critical (beyond the M2B what-if), using 1–6 month forecasts | Claude (planned; Codex: DB + UI parts) | P3 | M4-02, M4-09 | deferred |
| M4-04 | Rainfall what-if scenarios | Claude (planned; Codex: DB + UI parts) | P3 | M4-01 | deferred |
| M4-05 | E3 L2 XGBoost failure classifier: **real labels** (the simulated demo is SIM-02 in M2B); starts at ≥ 30 failure + ≥ 30 non-failure periods from ≥ 3 areas; leave-one-area-out; calibrated; shown only if it beats L1 | Claude (planned; Codex: DB + UI parts) | P3 | M3-06 labels, BW-R2 | deferred |
| M4-05b | E3 L3 survival model (needs approval of a survival library) | Claude (planned; Codex: DB + UI parts) | P3 | M4-05, age and failure dates | deferred |
| M4-06 | E4 community water stress, including research.md tiers (advisory → tanker → restriction → emergency) as water-board actions | Claude (planned; Codex: DB + UI parts) | P3 | tanker, population, supply data | deferred |
| M4-07 | E5 waterlogging, nowcast, flood-to-recharge ranking (research.md §5.6) feeding the Action Planner | Claude (planned; Codex: DB + UI parts) | P3 | terrain, land cover, hotspots, hourly rain | deferred |
| M4-08 | Ground Health Score | Claude (planned; Codex: map layer) | P3 | M4-02, M4-06 | deferred |
| M4-09 | 1–6 month outlook (India-WRIS monthly) | Claude (planned; Codex: DB + UI parts) | P3 | data verification | deferred |
| M4-10 | Automatic live scoring; hash-chained ledger | Claude (planned; Codex: DB + UI parts) | P3 | live history | deferred |
| M4-11 | Official correction of Hyderabad-district station coordinates | Claude (planned; Codex: DB + UI parts) | P3 | official station list | deferred |
| M5-01 | PWA install | Codex (planned) | P3 | M2 | deferred |
| M5-02 | Two-way WhatsApp, voice, Sarvam multilingual, PDF extraction | Claude (planned; Codex: UI and settings) | P3 | templates, Sarvam access | deferred |
| M5-03 | SMS alerts (DLT); separate mobile release; wider coverage | Joint (planned): Claude delivery; Codex mobile app and settings | P3 | DLT registration | deferred |

## 4. Risks by task

| Task | Risk | Fallback |
| --- | --- | --- |
| S-00 | Credentials not rotated (waived by user) | Keep RLS and column grants strict; rotate before any public deployment |
| M1A-04 | Bachupally's 74.5 m depth or gaps turn out unreliable | Promote the next 2022-start candidate (Uppal Ghmc or Chengicherla) as the M1 station |
| M1B-03 | XGBoost fails the gate | Valid outcome: observed-only warnings; failure shown on the Report Card |
| M1B-04 | Too few calibration errors | No interval shown |
| M1C-02 | NWDP outage | Archived snapshots; manual browser download |
| M2-06a | No verifiable geometry | Explicit unavailable state |
| M3-03 | Trial SMS not delivered to +91 | Supabase test numbers for the demo; failure documented |
| M3-04a | Sandbox not joined or lapsed | Re-join; delivery shown as failed, not resent blindly |

## 5. Verification checklist (M2 gate)

All items are **mandatory** except those marked *(optional, fallback)*. A failed mandatory item blocks the gate.

- **Data:** snapshot MD5 matches the portal; duplicate rerun adds no rows; a revised value recomputes its day; a forced fetch failure and a forced quality-gate failure keep the publication; the fetch date never replaces the measurement date; a station more than 7 days old shows Insufficient data live, while its issued history is unchanged.
- **Model:** no leakage or boundary crossing (R04); metrics reproduced from artifacts and seed; gate, near-zero-persistence and implausible handling; intervals from the calibration period only; observed and forecast evaluated independently; every decision-table row; ranking order.
- **Experience:** station search with no MapTiler key; place search *(optional, fallback: station search)*; geolocation granted and denied; outside coverage; nearby suggestions don't auto-open; Map/List; warning legend; exploitation legend with year *(optional, fallback: explicit unavailable state)*; attribution visible; panel non-modal and sheet modal focus behaviour; close keeps map state; History gaps; Report Card shows passed, failed and training-unavailable stations; stale, expired and rollback states; empty and failed states; 360 px and 1440 px.
- **Action Planner and borewell stress:** low evidence shows only verify and no-regret steps; no supply-change or tanker step under Low evidence; no recharge pit where the water table is shallow; every action shows a source or "general guidance"; History shows the plan as issued; L0 label says "near this station".
- **Security:** anonymous-access tests pass; internal columns hidden; no `sb_secret` in `frontend/dist`; no phone numbers in logs; credentials rotated.
- **Local delivery:** clean build; the documented run sequence works from scratch; the offline JSON fallback works; tracker updated.

## 5a. Acceptance tests for the second-audit findings

| Finding | Test(s) | Milestone |
| --- | --- | --- |
| R01 credentials and local-only | T-LOCAL (rotation waived by the user 2026-11-28) | M1A |
| Raw-dataset protection (user decision 2026-11-28) | T-RAW-RO (mandatory); M1C-00 before M1C-02 | M1A, M1C |
| R02 evidence quality | T-ML (formulas, rounding, band edges, ranking ties); UI label check in M1C-04 | M1B, M1C |
| R03 multiple model versions | T-ML (distinct IDs); T-PUB-B / T-PUB-D (several models per publication, exact model per outlook); Report Card lists training-unavailable stations | M1B, M1C |
| R04 boundary leakage | T-ML boundary and leakage tests | M1B |
| R05 alert-status permissions | T-AUTH-2a | M3 |
| R06 expiry and rollback | T-R06-B (Claude), T-R06-D (Codex) | M1C |
| R07 retries and unchanged source | T-R07 | M1C |
| Action Planner (rev 4) | T-ACT-1, T-ACT-2 | M2, M2B |
| Borewell engine (rev 4) | T-BW; exceedance reliability report | M2B |

## 5b. Deferred empirical decisions

These are set from real evidence, not in Phase 0. Each keeps its proposal until its milestone records a decision in the tracker.

| Decision | Starting proposal | Validation method | Milestone | Acceptance criterion |
| --- | --- | --- | --- | --- |
| Suspect cleaning thresholds | ≥ 0; > 100 m; 5 m jump vs trailing 24 h | Review flagged Bachupally readings against plots | M1A-05 | Every flagged class reviewed; thresholds recorded with examples. **Approved for initial modelling 2026-11-29 (D2)** |
| `min_training_rows` and long lags | 150; drop lags 21/28 if short | Row counts with and without long lags | M1A-05 | **150 approved 2026-11-29 (D3)**; feature set selected on development data in M1B |
| Observed completeness | 10 of 15 days | Distribution of valid days per window | M1A-04 / M1B-05 | Share of windows passing reported |
| Seasonal reference adequacy | ≥ 2 years, ≥ 10 values | Distribution of n per station and season | M1B-05 | Reported; eligibility rule applied |
| Minimum meaningful decline | 0.10 m | Realised 14-day change distribution vs sensor noise | M1B-05 | Value justified against noise level |
| Severity thresholds and cap | P90/P95/P99; n ≥ 20 / ≥ 50 | Reference sizes, warning evaluation | M1B-06 | Cap effect reported |
| Evidence weights | 0.50/0.50; 0.35/0.35/0.30 | Sensitivity of rankings to weights | M1B-06 | Ranking changes under ±0.1 weight shifts reported |
| Interval reliability | P10–P90, ≥ 30 errors, 70–90% coverage | Calibration vs evaluation coverage | M1B-04 | Shown only if the criterion holds |
| Release gate | ≥ 15 windows, ratio ≤ 0.95 | Evaluation period | M1B-03 | Gate result recorded (pass or fail) |
| Per-station vs pooled | Per-station | Identical cutoffs, dev period only | M2-02 | Choice recorded with dev metrics |
| Remaining pilot qualification | 7 candidates + 2 pending | M1A checks per station | M2-01 | Each station qualified or excluded with reason |
| Storage and performance | ~100–200 MB estimate | Measure after load | M1C-01, M2-03 | Measured size recorded |
| Rainfall and advanced engines | Deferred | Identical-cutoff backtest | M4 | Adopt only if better |
| L0 stress thresholds | P90 / P75; severity ≥ 2 | Share of station-weeks per level in the evaluation period | M2-10 | Levels not degenerate (no level > 70% of station-weeks); reported |
| L1 submergence and risk bands | 3 m; P ≥ 0.5 / 0.2; margins 2 m / 5 m | Exceedance reliability (F16); review with any real society data | M2B-03 | Reliability reported; bands recorded |
| Recharge-pit depth thresholds | Suitable ≥ 5 m, never < 3 m | REC-01 sources | REC-01 | Thresholds cited or changed |
| Rule thresholds in the action catalog | As in TRD §5.8 | REC-01 sources + shared test vectors | M2-11a | Each threshold cited or marked proposal |
| L2 label threshold | 30 / 30 / 3 areas | Leave-one-area-out stability | M4-05 | Recorded at training time |
| Simulator ranges (well depths, fractures, offsets, drawdown) | Documented proposal ranges | BW-R1 CGWB exploratory-well statistics if accessible | SIM-01 | Ranges listed on the Report Card with their source or "assumed" |

## 6. Release and rollback

- **Release:** the local build plus a published pipeline run, at an authorized commit (G-01).
- **Derived-output rollback:** `db/scripts/rollback_publication.sql` (TRD §12.1).
- **Raw-import rollback:** `--from-snapshot <id>` re-import, creating a new publication.
- **Code rollback:** revert to the last gate commit. This requires G-01 commits; without them, code rollback isn't available, and the tracker says so.
