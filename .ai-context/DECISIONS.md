# Confirmed decisions

## Decision register

One row per consequential user decision. Rules are in AgentRules §6.7. **Status:** `confirmed` (the user told the coordinator, or confirmed a report), `reported` (one agent says the user told it; not usable by the other until confirmed), `open` (needs the user), `superseded`. **Ack:** the agent has read it and works to it.

| ID | Date | Decision (short; the detailed entry or handoff holds the rest) | Status | Ack: Claude | Ack: Codex |
| --- | --- | --- | --- | --- | --- |
| D-01 | 11-29 | Existing Supabase credentials used without rotation; risk accepted. Handling, RLS, access control and Git rules unchanged. Supersedes G6, S-00, F-18, C01 | confirmed | yes | yes |
| D-02 | 11-29 | CT-01 to CT-05 and CT-10 are the agreed v1 contracts | confirmed | yes | yes |
| D-03 | 11-29 | S1–S4 as stated by the user. Public coordinate and quality notes only where their content is fit for the public. No secrets, private operations data or internal diagnostics | confirmed | yes | — |
| D-04 | 11-29 | Codex was conditionally authorized to apply 0001–0004 at `1e9c6e9f81454485aa3e173d772ecbf75a234f30` to project `rhvmwneyhonpgmletbqc`, after preflight and security checks | confirmed | yes | yes |
| D-05 | 11-29 | **First measured-only publication to that project authorized**, only after: project, migration commit, live schema, contract versions, Codex's evidence, certificate-checked connection, backup and recovery, publication and rollback behaviour, and permissions are verified; unrelated resources preserved. A consequential discrepancy stops the live operation | confirmed; conditions open | yes | — |
| D-06 | 11-29 | Routine publication uses a dedicated least-privilege writer (or another approved narrow mechanism), never silently an administrator. Creating a role or applying any further live migration or security change needs authorization first | confirmed | yes | — |
| D-07 | 11-29 | Available operational forecasts stay blocked; a forecast-supporting migration needs separate authorization after a model is approved | confirmed | yes | — |
| D-08 | 11-29 | The 100 proposed `plausible` coordinate classifications are applied where the documented method holds. Never `confirmed`. 26 `conflict` and 20 `unverified` stay unmapped. No claim of exact well position or ward-wide conditions | confirmed | yes | — |
| D-09 | 11-29 | The ten preliminary Watches are presented as **needing verification**. Issued status and evidence unchanged; rule unchanged; no automatic public alert for them | confirmed | yes | — |
| D-10 | 11-29 | Forecasting research paused: no locked 2026 evaluation, no new models, NOAA archive deferred; failed results preserved | confirmed | yes | — |
| D-11 | 11-29 | M1C completion, M2, and independent M2B and M3 foundations in parallel subagent workstreams; unapproved numbers are proposed, not shipped | confirmed | yes | — |
| D-12 | 11-29 | Task-level commits for verified work. No merge into `master`, history rewrite or force-push | confirmed | yes | — |
| D-13 | 11-29 | No unattended scheduling, no notification delivery, no unapproved external service transaction | confirmed | yes | — |
| D-14 | 11-29 | Apply writer script `84a4902` to the live project, unchanged | open | — | — |
| D-15 | 11-29 | User sets the writer password; stored in ignored `backend/.env.writer` | open | — | — |
| D-16 | 11-29 | Publish local publication 3 as the writer (first publication can't be rolled back) | open | — | — |
| D-17 | 11-29 | Accept the backup position (public-schema dump; roles and platform schemas not covered) | open | — | — |
| D-18 | 11-29 | L0 stress choices L0-1…9 (`docs/L0AndWatchReview.md`) | open | — | — |
| D-19 | 11-29 | Watch verification choices WV-1…4 | open | — | — |
| D-20 | 11-29 | Borewell choices O1…O9 (`docs/BorewellContract.md`) | open | — | — |
| D-21 | 11-29 | Action Planner choices AP-1…9 (`docs/ActionPlannerContract.md`) | open | — | — |
| D-22 | 11-29 | Exploitation choices E1…E6 (`docs/ExploitationData.md`) | open | — | — |
| D-23 | 11-29 | Notification choices CT09-01…12 (`docs/M3Foundations.md`) | open | — | — |
| D-24 | 11-29 | Send the publisher e-mail | open | — | — |
| D-25 | 11-29 | **Temporary ownership exception:** Codex is unavailable (usage limit). Claude takes over the frontend transformation in `D:\Projects\HydroPulse-Codex` on `codex/implementation`, with verified task commits there. Backend and ML commits stay on `claude/implementation`. `db/` ownership unchanged. No merge | confirmed | yes | — |
| D-26 | 11-29 | Approved hybrid design selections (the ids listed in the user's frontend assignment) adopted from `finalhackyyy\hackathon`; unselected differences are not adopted; scientific, privacy and functional protections kept | confirmed | yes | — |
| D-27 | 11-29 | Push to the public repository `github.com/razi-m/hydropulse` ("Push publicly now", then "push everything"). `master`, `claude/implementation`, `codex/implementation`; no merge, no force; secrets, datasets and teammate reference folders stay out | confirmed | yes | — |

## Credentials, contracts and parallel execution (user, 2026-11-29, to Claude)

> **Resolved (2026-11-29):** the user later confirmed S1–S4 and Codex's conditional migration authorization directly to Claude (D-03, D-04).

- **Supabase credentials:** the user's latest instruction **supersedes every earlier rotation requirement** (G6, S-00, F-18, C01 and the conflict recorded earlier today). Continued use of the existing credentials **without rotation** is authorized and the user accepts the risk. Rotation isn't a blocker and isn't to be asked about again. This confirms the Codex entry below.
- **Unchanged:** credential handling, Git ignore, RLS, column grants, access control and authorization rules. **Applying any live migration needs separate explicit authorization.**
- **Contracts:** the user confirms the presented **CT-10, CT-01 and CT-05** directions. CT-03 v1 stays agreed.
- **Parallel execution** with subagents is the default: exclusive file ownership; the parent coordinator is the only writer of shared state and decision records.
- **Authorized:** the database loader (disposable local PostgreSQL only), offline exporter once its interface is agreed, coordinate research, quality diagnostics, operational readiness including the collector's network path, independent M2 preparation, and task-level commits. No merge, rebase or force-push.
- **Forecasting:** no further experiments; archive acquisition and training deferred until the core system is connected; no operational model.

## M1B-R decisions R-1…R-9 and backend priority (user, 2026-11-29, to Claude)

| ID | Decision |
| --- | --- |
| R-1 | The rainfall-enhanced model is **not qualified**. The locked 2026 test stays closed |
| R-2 | One additional development-only experiment: predict departures from the normal seasonal change |
| R-3 | Research archived issue-time rainfall forecasts. No unnecessarily large downloads and no forecast-driven models without approval |
| R-4 | Stronger release criteria approved **for development reporting**. Exact thresholds are finalized before any locked evaluation |
| R-5 | The 15 proposed test stations and the relaxed rule are **provisionally** approved. Original screening results preserved; the list is frozen before any locked evaluation |
| R-6 | Progress CT-05 to completion, with at least 30 eligible calibration errors; define formats, nullability, visibility and exceedance reliability; obtain Codex's consumer agreement |
| R-7 | Separate commits authorized for M1B-R work, backend preparation and documentation. **No merge into `master`** |
| R-8 | Weekly collection stays manual. Prepare and verify scheduling instructions without activating them |
| R-9 | Prepare the final publisher e-mail and verified recipient. **Claude doesn't send it** |

- **Backend priority (milestone amendment):** measured-only backend implementation proceeds independently of a successful forecasting model (ImplementationPlan “MB”). The forecasting gate is **not** passed. Scientific and security requirements are unchanged.
- **Authorized:** credential-free backend functionality and local integration preparation that needs no unresolved contract; commits for newly authorized credential-free backend work and related records.
- **Not authorized:** opening locked evaluation data, publishing a new operational model, live database access, merging into `master`.
- Original M1B (failed gate) and all historical experiments are preserved.

## Current Supabase integration authorization (2026-11-29)

The user explicitly accepts the risk of using the existing Supabase credentials and authorizes their use without rotation for authorized database integration once the relevant interface contracts are agreed. This supersedes the Supabase rotation prerequisite in G6/S-00 and earlier project records. Keep credentials Git-ignored, restrict access to the roles and operations each task requires, and enforce RLS, column grants and existing authorization controls. This decision applies to Supabase only. Applying any live migration still requires explicit user authorization.

Confirmed by the user on 2026-11-28 while reconciling `HydroPulse-Claude-Context.md` with `research.md` (JalDrishti). Organizer brief: `docs/reference/problem-statement-1705.jpg`. Map style reference: `docs/reference/neer-vazhvu-map-reference.png`. Judging and submission criteria are still unknown.

## Revision after the Phase 0 audit (2026-11-28)

Confirmed by the user after the external Phase 0 audit. These override earlier entries below where they conflict.

- **No time limit.** The six-hour budget is removed. Milestones end at go/no-go gates instead of time boxes, and work still proceeds in priority order.
- **Roadmap:**
  - M0: Phase 0 correction and approval.
  - M1A: data feasibility (Bachupally).
  - M1B: ML proof of concept.
  - M1C: one station end to end.
  - M2: groundwater MVP.
  - M3: personalization (phone OTP, saved areas, WhatsApp alerts), moved out of the MVP but still planned.
  - M4: advanced intelligence.
  - M5: product expansion.
- **OTP provider:** Supabase phone auth with **Twilio Verify** on the Twilio free trial. The trial sends only to verified caller IDs. Supabase test phone numbers with fixed OTPs are the demo fallback.
- **Refresh schedule:** Weekly on Monday at 06:00 IST, plus on demand.
- **Model scope:** Start with a Bachupally-only XGBoost model. Pooling across stations is evaluated in M2 on identical cutoffs and chosen on the development period only.
- **Evidence presentation:** "Evidence quality NN/100" with missingness shown separately. It is never presented as a probability.

## Revision 3 (second audit, 2026-11-28)

**Confirmed user decisions.** No new ones were made in this pass. The decisions above still stand.

**Audit recommendations adopted.** These are documentation corrections, not user decisions; the user can overrule them at approval.
- **R01:** credential rotation blocks only operations that use those credentials (M1C onward). M1A–M1B are local-only.
- **R02:** evidence quality = 100 × weighted sum, rounded half up. Bands: High ≥ 75, Medium 50–74, Low < 50. Deterministic ranking.
- **R03:** a publication can link several model versions. Model identity includes the station or training-subset fingerprint.
- **R04:** purged period boundaries. Tuning uses development results only, intervals calibration only, the gate evaluation only.
- **R05:** owner-only column grants plus RLS for alert status (M3).
- **R06:** read-time validity using four separate timestamps. Expired outlooks are never active. Rollbacks are labelled and never alert.
- **R07:** a processing fingerprint decides reprocessing. Downloaded, validated and published snapshot states are tracked. Crash recovery is defined.
- **Other:**
  - `coord_status` plausible vs confirmed;
  - no automatic series merging;
  - three tabs in M1–M2;
  - same-duration observed reference;
  - no fabricated lags;
  - severity cap for small reference samples.

**Empirical proposals.** Still open, listed in `docs/ImplementationPlan.md` §5b with their validation milestone.

**User decision (2026-11-28).**
- **Final phase (M5):** Sarvam multilingual support (Telugu/Hindi/Urdu), the voice bot (Twilio Voice + Sarvam STT/TTS) and any other extra features. Kept in the docs, not built earlier. A Sarvam API key is needed then.
- **Priority now:** the user wants serious work on **E3 borewell failure** and a **recommendation engine**. They instructed the agent to add both to the docs, get ready for implementation, and decide unclear points as a hackathon judge would.

## Revision 4: decisions made by the agent under user delegation (2026-11-28)

The user can overrule any of these. Rationale: the brief explicitly asks to "predict which borewells are likely to fail" and to "recommend steps such as rainwater harvesting, recharge pits, staggered pumping or shifting to supplied or recycled water", while "showing uncertainty clearly". A judge rewards visible, working answers to both that stay honest about sparse data.

| # | Decision | Supersedes |
| --- | --- | --- |
| D1 | **Failure definition:** dry ≥ 3 consecutive days, or yield below the society's minimum ≥ 7 consecutive days. Mechanical faults excluded. H = 14 days (L1); 90 days (L2, proposal). | — |
| D2 | **E3 layers:** L0 area borewell stress (M2); L1 Borewell check from the society's own data (M2B); L2 learned model when labels exist (M4); L3 survival model on the roadmap. | E3 entirely at M4-05 |
| D3 | **Hard-rock rule:** never present pump depth minus station level as a margin; well-specific output requires the society's own resting level; disclose drawdown and mechanical-fault limits. | research.md L1 as written |
| D4 | **Model rule amended:** XGBoost stays the only trained algorithm family, used for regression (forecast) and, in M4, classification (L2). No Random Forest. Survival only with later approval. | "XGBoost regression only" |
| D5 | **Labels:** consented in-app failure logs (M3); tanker proxy only after verification, tagged; ~~no synthetic labels in the product~~ **amended by the user 2026-11-28: labelled, isolated simulated logs allowed for the L2 demo (see below)**. | research.md synthetic demo labels |
| D6 | **Privacy:** borewell profiles stay browser-only until M3; server storage and label use each need separate consent. | — |
| D7 | **Action Planner:** rule-based, cited, proportional catalog; area scope stored with issued warnings; society scope computed in the browser; water-board actions in the ranked list. The top area action becomes the headline. | "Single shared action" |
| D8 | **New milestone M2B** (Borewell check + society actions) between M2 and M3. A research track (REC-01/02, BW-R1/R2, read-only) can run in parallel after approval. | Roadmap M0–M5 (extended) |

Numeric thresholds in these designs are **proposals**, validated per ImplementationPlan §5b.

## User decisions after revision 4 (2026-11-28)

- **Phase 0 approved:** revision 4, including D1–D8, approved by the user. P0-07 done.
- **Research approved:** REC-01/REC-02 approved and run; results in `docs/ActionSources.md`.
- **Credential rotation waived:** the user said rotation "isn't necessary". Interpreted as: S-00 is waived and no longer gates M1C; the user accepts the risk of the credentials that were shared in chat. Recorded as a known risk, not a blocker. *(Agent interpretation; the user can correct it.)*
- **Simulated borewell failure logs allowed** (user request; amends D5). A physics-based simulator generates synthetic failure logs to demonstrate and test the L2 pipeline before real labels exist. Guardrails, set by the agent as the judge:
  - always labelled "Simulated";
  - never mixed with real or proxy labels;
  - never reported as real-world accuracy;
  - kept out of user tables;
  - metrics on simulated data labelled "simulation self-consistency".
  
  Real L2 remains gated on real labels (M4).
- **Verification levels for citations:** `primary` / `reported` / `unverified`. "Reported" (a dated news report of an official order) is acceptable for display, with the outlet and date shown. Added because the primary government PDFs couldn't be read from this environment.

## Dual-agent development framework (2026-11-28)

**Confirmed by the user's instructions** (operational framework brief, 2026-11-28):
- **Claude Code** owns ML, data and backend (`ml/`, `backend/`) and is the initial **integration coordinator**.
- **Codex** owns frontend and database (`frontend/`, `db/`).
- **The user** is the final authority (`AGENTS.md` rule 15).
- **Shared-document maintainers** as in the `AGENTS.md` table. One tracker only.
- **Git isolation:** one worktree and branch per agent; the integration workspace on `master` holds the authoritative shared state. Commits, merges and worktree creation need user authorization.
- **No self-approval:** independent review on committed snapshots; neither agent approves its own milestone.

**Approved by the user 2026-11-28** (WF-01; subject to the mandatory milestone gates, approved product scope and independent Codex review):
- the task ownership assignments in `docs/ImplementationPlan.md` (Owner column, §2.1), including the split tasks M1C-07a/b/v, T-PUB-B/D, T-R06-B/D, M2-06a/b, M2-11a/b, M3-04a/b and T-AUTH-2a/b;
- the contracts registry (`docs/TRD.md` §15) and the change procedure (`docs/AgentRules.md` §6.4);
- the single-writer handoff convention (`OPEN` / `ACKNOWLEDGED`) and the "Active claims" stages in STATE.md;
- the worktree plan (`ImplementationPlan` §2.5): branches `claude/implementation` and `codex/implementation`; paths `D:\Projects\HydroPulse-Claude` and `D:\Projects\HydroPulse-Codex`; raw data read-only from the integration workspace via `HYDROPULSE_RAW_DIR`.

**Approved and in effect (2026-11-28):** dependency amendments PA-00…PA-07 (`ImplementationPlan` §2.4), applied to the task tables and graphs.

**User instructions for setup (2026-11-28):**
- no Supabase credentials in either worktree at setup;
- M1A and M1B run without database credentials;
- the Claude worktree reads raw data read-only from the integration workspace;
- datasets, artifacts and credentials stay outside Git;
- WF-02 (commit) and WF-03 (worktrees) await separate authorization.

**Approved ownership exceptions:** none.

**PA-00 limited exception (user authorization 2026-11-28):** Claude Code may begin M1A-01, with its directly associated local verification, while Codex independently completes WF-05. It applies to M1A-01 only. It doesn't complete WF-05, WF-06 or the M1A gate, doesn't authorize commits or merges, and changes no other gate or ownership rule.

**WF-05 reconciliation and M1A authorization (user, 2026-11-28):**
- Codex's WF-05 review (verdict **FAIL**) is accepted; findings register in `docs/ImplementationPlan.md` §2.7.
- **Ownership exception:** Codex maintains `docs/ActionSources.md` for REC-01, REC-02, BW-R1 and BW-R2. Claude reviews before adoption. No requirement or threshold changes by Codex.
- **Local progression** within an authorized milestone (AgentRules §6.2).
- **WF-06 approved:** M1A → Claude; REC-01/02, BW-R1/R2 and independent review of committed M1A snapshots → Codex.
- **M1A authorized as a whole** (M1A-01…05, T-DATA, T-LOCAL, T-RAW-RO). Stop at the M1A gate.
- **Git:** authorized a reconciliation documentation commit, the M1A-01 commit, non-destructive worktree synchronization, and task-level M1A commits after local tests pass. No merge of implementation into `master` before the gate review; no force-push, reset or rebase.
- **Credential rotation remains a security requirement**, to be resolved before M1C database access. Not performed now.
- This replaces the PA-00 limited exception, which is now moot.

**M1A gate approval and decisions (user, 2026-11-29).** The parallel framework (`dfbb4d1`) is approved. M1A gate **approved** on the local verification and feasibility evidence.
- **D1:** Bachupally stays, provisionally, as the first station. The ~74.5 m plateau is a documented data-quality limitation. Model results are also reported with and without plateau periods, **as a diagnostic only**; no selective exclusion in official metrics. If the station proves unsuitable, propose the next qualified fallback.
- **D2:** existing cleaning thresholds approved for initial modelling.
- **D3:** `min_training_rows = 150`; optional long lags stay available; feature selection uses development data only.
- **D4:** weekly backtest cutoffs are **Mondays**, fixed before errors are computed; no interval if fewer than 30 eligible calibration errors; no cutoff manipulation.
- **D5:** independent coordinate verification is required before mapping stations; unverified positions are never shown as confirmed.
- **D6:** `st_7e3f920ee0df` is excluded from the pilot, with a quality note.
- **D7:** matplotlib approved (audit and visualization).
- **D8:** isolated Python 3.11 venv in Claude's worktree with the approved ML dependencies (XGBoost, pandas, NumPy, scikit-learn, matplotlib, pytest; python-dotenv from the approved stack); versions recorded; nothing unrelated.
- **Git:** synchronization and integration of M1A authorized; task-level M1B commits on `claude/implementation`; documentation commits separate.
- **M1B authorized** (M1B-01…07, T-ML), local and credential-free. Stop at the M1B gate. **M1C not authorized.** No Codex review of ML work.

**Parallel development correction (user, 2026-11-29)** — supersedes the earlier "No self-approval: independent review" and "independent Codex review" conditions above:
- Claude implements ML and backend, Codex implements frontend and database, **simultaneously**. Each tests and verifies its own work.
- **No routine cross-agent implementation review**; only on user request. All technical and security tests and user gate approvals are unchanged. The WF-05 review and its findings stay as history.
- Collaboration continues through contracts, handoffs and integration checkpoints. The coordinator role confers no supervision or audit.
- **Frontend foundation FE-01…FE-07 and DB-01 authorized now** (fixtures only; no Supabase client or database access; essential dependencies of the TRD §2 stack may be installed in `frontend/`). Research is secondary.
- Dependencies are split into implementation, contract and integration (PA-08…PA-11); CT-10 splits observation tables from CT-01; DB-02 added.
- The pending Codex review of M1A is cancelled. M1A stays at its gate; M1B isn't authorized.
- One documentation-only commit authorized; no other new Git operations.

**Raw-dataset protection (user decision 2026-11-28):**
- Originals under `HYDROPULSE_RAW_DIR` are opened read-only, and encoding repair and cleaning happen in memory. Nothing there is written, overwritten, renamed or deleted. Outputs go to `ml/artifacts/`.
- **T-RAW-RO** is a mandatory M1A gate test: MD5, size and modification time are unchanged before and after the full local run, and a write guard fails on any write in the raw directory. Owner Claude, review Codex.
- Future downloads go to a separate, configurable `HYDROPULSE_DOWNLOAD_DIR` (proposed default `ml/data/downloads/` in Claude's worktree). Snapshots there are immutable, checksum-verified and versioned, and never overwritten. Downloads and generated data stay Git-ignored.
- The download-directory configuration is finalized in **M1C-00, before M1C-02**.
- No filesystem permission changes for now; read-only is enforced by code and by T-RAW-RO.
- All earlier assignments, PA-00…PA-07, gates and architecture are unchanged; this only adds requirements.

**M1B gate decisions (user, 2026-11-29).**
- **G1:** M1B implementation completion and local verification results **accepted, with a failed forecast-release gate**. No Bachupally forecast is published. No merge of M1B code was authorized.
- **G2:** Bachupally is preserved as the original experimental baseline.
- **G3:** the completed M1B experiment is not modified or retroactively tuned. Its implementation, configuration, model artifacts, results and failed verdict are preserved.
- **G4:** the minimum of 30 eligible calibration errors stays.
- **G5:** CT-03 and CT-05 proposals (TRD §15.1) are to be presented for explicit approval; **not yet approved**.
- **G6:** prepare coordinate-verification and download-folder requirements ([M1C-PreparationRequirements](../docs/M1C-PreparationRequirements.md)). **No live database access until credentials have been rotated** (replaces the 2026-11-28 S-00 waiver).
- **G7:** Codex's adopted frontend (`1dac2e3`) is the **current frontend baseline**; **Leaflet + OpenStreetMap retained for now** (replaces MapLibre + OpenFreeMap until changed). All illustrative groundwater measurements, ward scores and forecasts must remain clearly distinguished from actual results. FE acceptance criteria unchanged; no integration into `master` authorized.
- **Product intent:** HydroPulse is fundamentally a groundwater forecasting and early-warning system; measured-data monitoring alone is not the intended final capability.
- **M1B-R (research):** investigation and decision report authorized only ([M1BR-InvestigationReport](../docs/M1BR-InvestigationReport.md)). No experiments, M1C, merges, Supabase access, new dependencies or application-code changes. No Codex involvement in ML research, implementation or review. The teammate frontend folder and ZIP are preserved and never staged; no `git add -A`; the uncommitted documentation moves are preserved.

**M1B-R authorization and data decisions (user, 2026-11-29, second message).**
- The M1B experiment is preserved unchanged; its artifacts are backed up with checksums.
- **CT-03 approved** (all items; short map labels kept beside full labels); needs Codex consumer-compatibility agreement, which is not an implementation review. **CT-05: six items approved; stays incomplete** until formats, visibility, nullability and consumer rules are defined.
- **DR-1** M1B-R approved (data foundation, screening, benchmarks, rainfall feasibility and value, multi-station design, initial comparisons; early stopping). **DR-2** official rainfall acquisition with limited network access, verified before use. **DR-3** investigate multi-station training and revised splits; document inspected data; the examined Bachupally 2026 evaluation is not reusable. **DR-4** simple research challengers (persistence, last year, trend, ridge, XGBoost); no operational model replacement without a separate decision. **DR-5** develop stronger criteria, keeping the minimum improvement; exact numbers before locked evaluation. **DR-6** experimental, locked-retrospective and prospectively validated operational forecasts are distinct; a retrospective pass is not released. **DR-7** prepare weekly snapshot collection; no unattended scheduling. **DR-8** prepare publisher questions; don't send.
- Shared data directory outside both worktrees (`D:\Projects\HydroPulse-Data`); originals not moved; datasets and artifacts excluded from Git.
- Independent credential-free backend preparation authorized; no migrations or Supabase.
- Stop for: final locked protocol, release criteria, operational model replacement, external services, live database access, consequential architecture changes.

## Scope and product

- **Name:** HydroPulse.
- **Scope:** Every JalDrishti feature is planned. ~~The build follows a staged cut line within the six-hour solo budget.~~ Superseded: there is no time limit. The HydroPulse context file defines the MVP; JalDrishti features beyond it go on the roadmap with their dependencies.
- **Delivery:** An English web app (React + Vite + TypeScript). The WhatsApp alert flow through the Twilio sandbox is in **M3** (superseded from the MVP). Voice calls, Sarvam and other languages are follow-on work.
- **Navigation:** Map, History and Saved Areas tabs, plus a public Model Report Card. Map includes a list view. The other JalDrishti pages (Borewell lab, Waterlogging, Recharge) arrive with their engines.
- **Map design:** JalDrishti's page and layer concept, in HydroPulse's own dark style inspired by Neer Vazhvu.

## Stack

- **Maps:** MapLibre with OpenFreeMap tiles, replacing Google Maps.
- **Search:** Keep Hyderabad-wide autocomplete. A compatible search provider still needs to be chosen and verified.
- **Backend:** Supabase (Postgres, Auth, row-level security). No separate application server.
- **Sign-in:** Phone OTP through Supabase Auth with Twilio Verify. The verified phone number is linked to the WhatsApp subscription.
- **Code placement:** `backend/` holds fetch, validation, publishing and the scheduler entry point. `ml/` holds cleaning, XGBoost training and backtesting, and scoring. `db/` holds migrations.

## Data

- **Groundwater:** Telangana Ground Water Department six-hourly CSVs from the National Water Data Portal (NWDP). The 2021–2025 file is used for station selection and backtesting; the 2026-onward file gives the latest outlook. India-WRIS monthly data is evaluated separately only if a 1–6 month outlook is added later.
- **Refresh:** A weekly Python refresh that can also be run on demand. A station is stale once its latest measurement is more than seven days old. Stale stations keep their last reading and its date visible, and show Insufficient data for new warnings. Revisit daily checks if gaps are frequent and the portal can signal an unchanged file without a full download.
- **Spatial:** Evidence comes from stations only. There is no interpolation and no borrowing of status from neighbouring stations. Areas without a station show as not monitored, with nearby monitored areas suggested.
- **Rainfall:** Left out of the initial forecast. After the groundwater-only model is validated, test the IMD daily district rainfall CSV: check its dates and locations, and use only rainfall available at each forecast date. Add it only if it improves forecasts on the same historical test dates.

## Model and warnings

- **Horizon:** The MVP forecast covers 14 days. A 1–6 month outlook is follow-on work.
- **Model:** XGBoost regression is the only trained forecast model. It predicts the change in groundwater depth 14 days after the latest measurement, using recent daily readings, 7- and 14-day changes, and time of year.
- **Evaluation:** Backtest in time order for each station, against persistence and, where data allows, the same period last year. **Persistence is the release gate:** if XGBoost cannot reliably beat it, show Outlook unavailable and keep only warnings supported by measured declines.
- **E2 in the MVP:** Show the past 14-day fall, the forecast next-14-day fall, and whether either is unusual for that station and season. Both windows are anchored to the station's last measurement. Watch rules use each station's seasonal history, with at least two prior years.
- **Deferred to after rainfall validation:** Weather-adjusted decline, rainfall scenarios and waterlogging nowcasts.
- **Deferred until a defensible critical threshold exists:** Days-to-critical.
- **Statuses:** The warning layer keeps No unusual decline detected / Watch / Insufficient data. The Ground Health Score is deferred until its components have real inputs.
- **Confidence display:** ~~A band and a reason, with the percentage secondary.~~ Superseded: "Evidence quality NN/100" with a band and reason; missingness shown separately.
- **Actions:** One shared, proportionate action, as in HydroPulse.
- **Exploitation layer:** CGWB/INGRES data at the finest verified unit: mandal/block if matching geometry and terms are verified, otherwise district. Show unavailable if neither can be verified. Always show the assessment year.

## Records

- **Issued forecasts and warnings:** Each is saved as a new, append-only record with the station, issue date, measurement date, forecast dates, model version and source snapshot reference. It preserves the forecast range, warning reason, confidence and action exactly as shown at the time. These records are displayed in the public History tab.
- **Backtest results:** Historical replay results stay in model evaluation.
- **Deferred:** Automatic scoring and hash chains.

## Follow-on (planned, not in the MVP)

E3 borewell failure, E4 community water stress, E5 waterlogging and recharge, the Ground Health Score, the 1–6 month outlook, rainfall scenarios, a two-way WhatsApp bot, voice, Sarvam multilingual support and PDF extraction, the PWA and a separate mobile release.

## Figures

Use only the organizer's figures: 6,000–7,000 tanker bookings a day in October, a 6.85 m yearly fall, a 17% rainfall shortfall, and a crisis possibly lasting until July 2027. Do not use research.md's 62,565 monthly tanker figure.

## Live schema authorization given to Codex (2026-11-29)

The user wrote: “I explicitly approve schema amendments S1, S2, S3 and S4 exactly as presented in your latest report.” They also wrote: “For S1, preserve the distinction between plausible and confirmed coordinates. Do not present plausible coordinates as independently verified station locations.”

The user retained conditional authorization for project `rhvmwneyhonpgmletbqc`, commit `1e9c6e9f81454485aa3e173d772ecbf75a234f30`, and migrations 0001 through 0004 in order. The user wrote: “Resolve the remaining pooler certificate identity and backup/recovery checks before applying the migrations. Do not disable certificate verification to bypass a connectivity problem.” They then directed: “Once the preflight conditions are satisfied: 1. Apply the four authorized migrations.”

Codex completed that verified deployment and read-only browser verification; no new live role or production data was created. The latest brief accepts the result and reserves the first groundwater publication for Claude. The writer SQL remains a local proposal pending separate live authorization.
