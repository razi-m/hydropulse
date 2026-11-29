# HydroPulse: Product Requirements Document

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28).** Post-approval amendments 4.1 are listed in [TRACKER.md](TRACKER.md). |
| **Date** | 2026-11-28 |
| **Event** | Datanyx '26, Problem Statement #1705 (UrbanTech) |
| **Inputs** | [Organizer brief](reference/problem-statement-1705.jpg), `HydroPulse-Claude-Context.md`, `research.md` (JalDrishti, used as a roadmap source), [.ai-context/DECISIONS.md](../.ai-context/DECISIONS.md) |
| **Related docs** | [TRD](TRD.md) · [User flows](UserFlows.md) · [Design](Design.md) · [Schema](Schema.md) · [Implementation plan](ImplementationPlan.md) · [Tracker](TRACKER.md) · [Agent rules](AgentRules.md) |

## 1. Problem statement

Hyderabad's housing societies draw water from municipal supply, borewells and private tankers, and each can fail on a different day. After a monsoon 17% short on rainfall, the CURE region averaged 6,000–7,000 tanker bookings a day in October 2026. Groundwater fell 6.85 m in a year, and the Chief Minister warned that the crisis could last until July 2027 (organizer brief and its [South First article](https://thesouthfirst.com/telangana/hyderabads-water-crisis-borewells-run-dry-tanker-bookings-surge-as-water-board-pushes-recycled-water/)). Communities often learn they are in trouble only when the tank is empty. Water board staff have no simple way to see which areas need attention first.

The brief asks for a website or app that tracks groundwater and borewell health at neighbourhood level, shows uncertainty clearly, and helps communities and authorities prioritize. Teams may focus on one part of the challenge: the trend model, borewell failure prediction, recharge planning, or the community-facing view.

**HydroPulse's focus:** a groundwater early warning backed by monitoring stations, delivered through a community-facing web view. It shows where groundwater is falling unusually fast, whether that is measured or forecast, and how far the evidence can be trusted. It covers the brief's other two asks honestly:
- **Borewells:** an area borewell-stress level for every station, plus a **Borewell check** where a society enters its own well details to see its margin and the chance of a problem in the next 14 days.
- **Actions:** an **Action Planner** that recommends the brief's steps (rainwater harvesting, recharge pits, staggered pumping, shifting to supplied or recycled water), each with a reason, timing and source. Separate actions are listed for water-board staff.

## 2. Vision

Every housing society and water board officer in Hyderabad can see early, from the nearest official monitoring station, whether groundwater there is falling faster than normal for the season, and how strong the evidence is. HydroPulse describes the aquifer near a station. It does **not** predict when a particular society's tank or borewell will run dry; that needs the building's own records, which the Borewell check (F14) uses when a society enters them.

## 3. Goals

| # | Goal |
| --- | --- |
| G1 | Turn official six-hourly telemetry into a station-level early warning for the Hyderabad pilot. |
| G2 | Separate **observed** decline (measured) from **forecast** decline (14-day outlook), and label which one triggered a warning. |
| G3 | Show uncertainty honestly: an evidence-quality score with a reason, missing data stated as a fact, forecast intervals only where calibrated backtests support them, and "Insufficient data" when the evidence is weak. |
| G4 | Rank areas by severity, then evidence quality, so authorities know where to look first. |
| G5 | Keep an exact public record of every issued outlook and warning, as it was shown at the time. |
| G6 | (M3) Let signed-in users save areas and receive a WhatsApp alert when a saved area goes on Watch. |
| G7 | Tell societies how exposed their borewells are: area stress from station data (M2), and a well-specific check from their own measurements (M2B). A learned failure model follows once real failure records exist (M4). |
| G8 | Turn every warning into proportionate, cited actions for residents and for the water board (M2), tailored to a society's own situation (M2B). |

## 4. Success metrics

| Metric | Target |
| --- | --- |
| Real stations processed end to end | 1 (M1C), then the qualified pilot set (M2) |
| Forecast skill | XGBoost day-14 MAE ≤ 0.95 × persistence on the held-out evaluation period, per published station. If not, the outlook is shown as unavailable and the failure appears on the Report Card. |
| Interval reliability | Intervals come from calibration-period errors; evaluation-period coverage of the 80% interval is 70–90%, or no interval is shown |
| Early-warning evidence | Hits, misses, false alarms and lead time of the forecast trigger reported for the evaluation period (retrospective) |
| Backtest evidence | Reproducible from stored source MD5s, feature config, seed and model version |
| Data integrity | A failed refresh never removes the last valid results. A fetch date never replaces a measurement date. |
| Public access | Map, list, history and report card work without an account |
| Privacy (M3) | No phone number or saved area is readable by another user (automated RLS tests) |
| Accessibility | Every status is readable without colour. All controls work by keyboard. Touch targets ≥ 44 px. |
| Responsiveness | Usable at 360 px phone width and on a 1440 px desktop |

### 4.1 Pilot stations (audit of 2021–2025 + 2026 files, 2026-11-28; proposal for approval)

Selection rule: inside the urban area; `coord_status` `plausible` or `confirmed` (not shared with another series, or ownership confirmed by an independent source); at least 2 prior years of same-season data for the late-November window; at least 89% of days covered in 2026; no suspect-sensor flag.

**Status:** Bachupally is provisionally approved as the M1 station, subject to the M1A checks. The other stations are qualified one by one in M2, using the same M1A checks: plots, monthly coverage, longest gaps, flagged readings.

| # | Station (district) | Telemetry since | Prior same-season years | 2026 days covered | Latest depth (27 Nov 2026) | Qualification |
| --- | --- | --- | --- | --- | --- | --- |
| **M1** | **Bachupally (Medchal)**, north-west, near Kukatpally/Miyapur | Oct 2022 | 2023, 2024, 2025 | 99% | 74.5 m (to be validated in M1A) | Provisional |
| 2 | Uppal Ghmc (Medchal), east | Oct 2022 | 2022, 2023, 2025 | 95% | 14.3 m | Candidate |
| 3 | Chengicherla (Medchal), east | Oct 2022 | 2022, 2023, 2025 | 98% | 26.3 m | Candidate |
| 4 | Gachibowli_1 @ 17.4419, 78.3538 (Ranga Reddy), west | Mar 2024 | 2024, 2025 | 99% | 8.8 m | Candidate |
| 5 | Nanakramguda_1 (Ranga Reddy), west | Aug 2024 | 2024, 2025 | 98% | 41.9 m | Candidate |
| 6 | Miyapur_1 (Ranga Reddy), north-west | Mar 2024 | 2024, 2025 | 94% | 2.2 m | Candidate |
| 7 | Quthbullapur_1 @ 17.5063, 78.4266 (Medchal), north | Aug 2024 | 2024, 2025 | 98% | 4.3 m | Candidate |
| 8 | Vanasthalipuram_1 (Ranga Reddy), south-east | Aug 2024 | 2024, 2025 | 98% | 12.9 m | Candidate |
| 9 | Serilingampally_2 @ 17.4801, 78.3210 (Ranga Reddy), west | Oct 2022 | 2022, 2024, 2025 | 99% | 24.3 m | **Pending:** shares coordinates with Boiguda (Hyderabad); ownership unconfirmed |
| 10 | Madhapur_1 (Ranga Reddy), west | Aug 2024 | 2024, 2025 | 98% | 12.2 m | **Pending:** shares coordinates with Kishanbag (Hyderabad); ownership unconfirmed |

Not in the pilot, with the reason:

- **Kukatpalli, Kphb and Malkajgiri:** only 1 prior same-season year, because 2024 has about 22 days of data. They can be shown with readings, but the seasonal Watch comparison is unavailable for now.
- **Kondapur_2:** suspect sensor.
- **Hyderabad-district stations in conflict pairs:** coordinate ownership unconfirmed. A matching locality name alone doesn't establish which physical station owns a series.

## 5. Target users and personas

| Persona | Need | What HydroPulse gives them |
| --- | --- | --- |
| **Lakshmi, secretary of a gated-community residents' association (Bachupally / Kukatpally side)** | Early notice before the society's borewells weaken, so tankers can be booked and pumping staggered in time | Area status, latest depth and date, 14-day outlook, one action; WhatsApp alert on Watch in M3 |
| **Ravi, assistant engineer at the water board** | Which areas to inspect first this week, and how reliable the signal is | Ranked list by severity and evidence quality, issued history |
| **Builder or planner** | Groundwater context for a site before committing to borewell-dependent supply | Station history, official exploitation category and assessment year |
| **Researcher or faculty member** | Whether the forecast is any good | Public Model Report Card: backtest error against benchmarks, data limitations |

One dashboard serves everyone. There are no role-specific views in the MVP.

## 6. User stories

| ID | As a… | I want to… | So that… |
| --- | --- | --- | --- |
| US1 | visitor | open a map of Hyderabad and see each monitored area's status at a glance | I can tell whether my area is under stress |
| US2 | visitor | search a locality or use my location | I land on the area I care about |
| US3 | visitor | open an area and read its warning, suggested action, latest depth and date, outlook and evidence quality | I understand what is happening and how strong the evidence is |
| US4 | water board officer | switch to a ranked list | I can prioritize inspections, even if the map fails to load |
| US5 | visitor | see when an area has no monitoring or insufficient data | I don't mistake missing data for safety |
| US6 | visitor | view an area's dated history of readings and issued warnings | I can check what was said and when |
| US7 | visitor | switch to the official groundwater exploitation layer | I can see longer-term extraction pressure |
| US8 | resident (M3) | sign in with my phone and save areas | I can come back to them quickly |
| US9 | resident (M3) | get a WhatsApp alert when a saved area goes on Watch | I don't have to keep checking |
| US10 | researcher | see backtest results against simple benchmarks, including stations where the model failed | I can judge whether to trust the outlook |
| US11 | society manager | see what to do now, ranked, with a reason, timing and source for each step | I can act before the tank runs low |
| US12 | society manager | enter my borewell's pump depth, driller's water-struck depths and our own water level | I get a margin and a 14-day risk for **my** well, with honest caveats |
| US13 | water board engineer | see suggested water-board actions next to each ranked area | I can plan inspections, tanker allocation and recharge drives |
| US14 | society manager (M3) | log when our borewell ran dry or weakened | the system can learn real failure patterns over time |

## 7. Features

Delivery order follows the roadmap in [ImplementationPlan](ImplementationPlan.md): M1A data → M1B ML → M1C one station end to end → M2 groundwater MVP → M3 personalization → M4 advanced intelligence → M5 expansion. Milestones end at go/no-go gates; there is no time limit.

### 7.1 Groundwater MVP (M1–M2)

| ID | Feature |
| --- | --- |
| F1 | **Data pipeline:** weekly import of official telemetry CSVs, two-tier validation, batch quality gates, raw snapshot archive, daily station series, safe republishing |
| F2 | **Station audit:** coverage (annual and monthly), gaps, coordinate conflicts, flagged readings, reproducible audit artifacts |
| F3 | **14-day outlook:** XGBoost day-14 forecast, released only for stations where it beats persistence on the held-out evaluation period |
| F4 | **Watch warning (E2 MVP):** observed and forecast 14-day declines, each evaluated independently against the station's same-season history; full decision table (TRD §5.3.4) |
| F5 | **Severity and evidence quality:** ranking by severity, then evidence quality; missing data shown as a fact |
| F6 | **Map tab:** MapLibre dark map, station pins, warning layer and official exploitation layer with separate legends, Map/List toggle, area details panel or bottom sheet |
| F7 | **Search:** station-name search (no provider needed), MapTiler Hyderabad autocomplete, "Use my location" |
| F8 | **History tab:** dated feed of measured changes and issued outlooks and warnings, plus an accessible readings table |
| F11 | **Model Report Card:** public backtest evidence for passed **and failed** stations, warning evaluation, limitations |
| F12 | **Area borewell stress (E3 L0):** High / Elevated / Normal / Not assessable per station, from seasonal depth percentile, Watch status and exploitation category (TRD §5.7.3) |
| F13 | **Action Planner v1 (area scope):** ranked, cited community actions in area details and water-board actions in the ranked list; proportional to evidence; stored with each issued warning (TRD §5.8) |

### 7.1a Borewell check and society actions (M2B)

| ID | Feature |
| --- | --- |
| F14 | **Borewell check (E3 L1):** the society enters pump depth, water-struck depths, and its own resting and pumping levels. Shows margins now and at day 14, the probability of reaching the dry-risk or yield-risk depth (only where the forecast passed its gate), and an "if the recent rate continued" day count capped at 60. Stored in the browser only (TRD §5.7.4). |
| F15 | **Action Planner v2 (society scope):** adds society-specific steps (tanker planning, recharge pit suitability, desilting, survey before deepening) and a rooftop-harvesting volume estimate once rainfall sources are verified |
| F16 | **Exceedance reliability on the Report Card:** how well the station-level "chance of passing a depth" matched reality in the evaluation period |

### 7.2 Personalization (M3)

| ID | Feature |
| --- | --- |
| F9 | **Saved Areas tab:** phone OTP sign-in (Supabase Auth + Twilio Verify, trial), save and remove areas, sign out, account deletion request |
| F10 | **WhatsApp alert:** Twilio sandbox alert to consenting users when a saved area newly goes on Watch, with a delivery state machine to prevent duplicates |
| F17 | **Saved borewell profiles and failure logs:** profiles stored in the user's account (moved from the browser with consent); dated dry or low-yield episodes logged under the failure definition. These become L2 labels **only with explicit consent**. |

### 7.3 Advanced intelligence and expansion (M4–M5)

- **M4:** rainfall as a forecast input (IMD daily district rainfall, adopted only if it improves the same backtest), plus the follow-on items below.
- **M5:** PWA install, a separate mobile release, more notification channels, wider geographic coverage.

### 7.4 Follow-on roadmap detail

Taken mainly from JalDrishti (`research.md`). Each needs its own data verification first.

| Item | Prerequisite |
| --- | --- |
| E2 weather-adjusted decline and Theil-Sen decline velocity | Validated rainfall series |
| Days-to-critical (validated forecast) | The M2B "if the recent rate continued" count is a what-if. A validated version needs longer-horizon forecasts (1–6 months) |
| Rainfall what-if scenarios | Validated rainfall model |
| E3 L2 XGBoost failure classifier (M4) and L3 survival model (roadmap) | ≥ 30 consented failure episodes + ≥ 30 non-failure periods from ≥ 3 areas (L2); well age and failure dates for many wells (L3) |
| Recharge-site ranking (research.md §5.6) and E4 water-stress tiers | Waterlogging, terrain and land data (E5); supply, demand and tanker data (E4) |
| E4 community water stress (demand vs supply) | Population, supply and HMWSSB tanker data |
| E5 waterlogging risk map, nowcast and flood-to-recharge matching | Elevation data, land cover, hotspot lists, hourly rainfall |
| Ground Health Score (0–100) | Real inputs for all five sub-indices |
| 1–6 month outlook | India-WRIS monthly series, evaluated separately |
| Automatic forecast scoring, hash-chained ledger | Live forecasts accumulating |
| Two-way WhatsApp bot, voice calls, Telugu/Hindi/Urdu via Sarvam, PDF extraction | Approved WhatsApp templates, Sarvam access |
| SMS water-stress alerts | India DLT registration |
| Separate mobile release | Reuses the same database, auth and pipeline |

## 8. Functional requirements

| ID | Requirement |
| --- | --- |
| FR1 | The pipeline fetches the NWDP resource metadata first and downloads a file only when its hash or last-modified time has changed. |
| FR2 | Every downloaded file is archived unchanged with its MD5, size, source URL and fetch time, outside the app database. |
| FR3 | Each batch is validated before publication using **two tiers** (TRD §5.1). **Hard-invalid** rows (unparseable time, non-numeric value, sentinel-scale magnitude) are rejected and counted. **Suspect** rows (at or above ground, beyond the plausible depth range, sudden jumps, conflicting duplicates) are **kept with a quality flag**, excluded from modelling, and reviewed. Identical duplicates are collapsed. Batch quality gates protect the current publication. |
| FR4 | Depth is stored in metres below ground as a positive number. A rise in depth is a fall in water level. |
| FR5 | Each station gets a stable internal ID derived from district, source name and coordinates, because the source has no station code. |
| FR6 | Only stations with `plausible` or `confirmed` coordinates are mapped, with their provenance shown. `plausible` means in bounds and unshared, and is not proof of identity. Stations with `conflict` or `unverified` coordinates are not mapped and are listed on the Report Card. Series are never merged automatically. |
| FR7 | Daily levels are the median of the valid readings that day (IST). Missing days stay missing and are never filled. |
| FR8 | Validity is **computed at read time** (TRD §5.3.5). A station is **stale** when its latest measurement is more than 7 days old. An issued warning is **out of date** when its own input measurement is more than 7 days old, even if newer readings exist (e.g. after a rollback). Either case shows **Insufficient data**, with the last reading and date visible. Outlooks past their target day are **expired** and never shown as active. Original issued records stay unchanged in History. |
| FR9 | The observed window ends at the station's last measurement (baseline within ±2 days of 14 days earlier). The outlook is the day-14 endpoint after it, with exact dates shown. |
| FR10 | **Watch** follows the decision table in TRD §5.3.4. Observed and forecast triggers are evaluated independently, each against same-season history from at least 2 prior years. A Watch also needs an actual decline of at least 0.10 m. Otherwise the area explains which evidence is unavailable. |
| FR11 | Forecast-based triggers are suppressed for stations where XGBoost does not beat persistence, or where the forecast is physically implausible. Observed triggers still apply. |
| FR12 | Areas are ranked by severity, then evidence quality. Low-evidence Watches keep their severity colour, use a dashed outline and are labelled **Needs verification**. |
| FR13 | Every published outlook and warning is stored as a new, append-only record with its exact inputs (measurement timestamp, baseline, values), model version, source snapshots, evidence quality, reason and action as shown. |
| FR14 | A failed refresh, failed quality gate or unchanged source keeps the last valid publication live, records the outcome, and still refreshes freshness information. |
| FR15 | Public pages need no sign-in. Saved areas and WhatsApp subscriptions (M3) need phone OTP sign-in. |
| FR16 | (M3) A WhatsApp alert is sent at most once per user, per issued Watch. A send whose outcome is unknown is never retried automatically. |
| FR17 | Area details show the warning and action first, then the latest individual reading and the daily median used by the model (with times), station and source, the day-14 outlook with dates and interval (when supported), **evidence quality at issue** with the reason, the live age of the latest measurement, and the actual missing-day count. When only one trigger is available, the text names the missing evidence instead of giving blanket reassurance. |
| FR18a | During M1–M2 the app has three tabs: **Map, History, Report Card**. Saved Areas is added in M3. |
| FR19 | Borewell failure means **dry for ≥ 3 consecutive days** or **yield below the society's minimum for ≥ 7 consecutive days**. Mechanical faults are excluded, and the UI says so (TRD §5.7.1). |
| FR20 | Area borewell stress (L0) is computed for every published station and labelled "near this station", never "your borewell". |
| FR21 | The Borewell check never presents pump depth minus station level as a margin. A well-specific result requires the society's own resting level (the offset). Without it, only "station-level context" is shown. Unknown drawdown is disclosed. |
| FR22 | Borewell probabilities are shown only when the station's forecast passed its gate, are derived from calibration-period errors, and state how many errors they rest on. Day counts beyond 14 days are labelled "if the recent rate continued" and capped at 60. |
| FR23 | Borewell profile data stays in the browser until M3; nothing is sent to a server. In M3, server storage and use as labels each require separate consent. |
| FR24 | The Action Planner recommends only catalog actions. Each shows a reason, timing and a verified source, or a "general guidance" label. Low evidence limits it to monitoring, verification and no-regret steps. Supply-change and tanker steps need Medium or High evidence. Recharge pits are never suggested where the water table is shallow. |
| FR25 | The area-level action plan is stored with each issued warning (catalog version + ranked actions), so History shows what was recommended at the time. |
| FR26 | Every borewell and action output says it is general guidance, not an engineering survey, and promises no outcome. |
| FR27 | Simulated borewell failure logs (TRD §5.7.7) are used only for the labelled L2 pipeline demo. They are always marked "Simulated", never mixed with real or proxy labels, never written to user tables, and never presented as real-world accuracy. |
| FR28 | Action sources show their verification level: official document; "Reported by <outlet>, <date>"; or "General guidance" ([ActionSources.md](ActionSources.md)). |
| FR18 | The exploitation layer shows the official category, extraction percentage and assessment year at the finest verified unit, or an explicit "unavailable" state. |

## 9. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Security | Credentials shared in chat may be used without rotation (user decision 2026-11-29, risk accepted). Row-level security on every table, column-level grants that hide internal fields, and automated anonymous-access tests. The secret key and database URL live only in `backend/.env`. The browser gets only the publishable key. No secrets or phone numbers in logs or public tables. |
| Privacy | Phone numbers stay in Supabase Auth. Saved areas are readable only by their owner. |
| Performance | First map render under 3 s on a mid-range phone over 4G. Public status data is under 200 KB. |
| Reliability | The pipeline is safe to rerun. Downloads retry and resume, because the portal drops connections. |
| Scalability | Designed for all Telangana stations. The pilot filters by district. Adding stations is a configuration change. Storage and performance figures are estimates until measured in M1C/M2. |
| Accessibility | WCAG 2.1 AA contrast, keyboard operation, visible focus, text status labels, list view as the map alternative. |
| Maintainability | Code ownership by folder (frontend, backend, ml, db). Planning docs and tracker kept in sync. |
| Reproducibility | Each backtest and published outlook can be traced to a source snapshot and model version. |

## 10. Risks

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| NWDP drops connections (seen 2026-11-28) | High | Medium | Retries, resumable downloads, keep the last valid publication, manual download fallback |
| Wrong station coordinates (12+ Hyderabad-district stations share coordinates with Ranga Reddy stations) | Confirmed | High | Coordinate audit flag. Pilot starts with Medchal and Ranga Reddy urban stations. Unverified stations are not mapped. |
| XGBoost does not beat persistence | Medium | Medium | Outlook unavailable; observed warnings still work; result reported on the Report Card |
| Too few same-season years for some stations | **Confirmed** | Medium | Most urban telemetry started Feb–Sep 2024, so many stations have only 2 prior years in late-year windows and 1 in Feb–Jul windows. Stations without 2 prior years show "seasonal comparison unavailable". Pilot favours stations from 2022. |
| 13 older `TSGWD_####` stations stopped reporting in Apr 2025 | Confirmed | Low | Used for model training and backtests only; not mapped as live stations |
| Indian SMS OTP delivery fails | Medium | Medium | Test early. Public features don't depend on sign-in. Record it in the tracker. |
| WhatsApp sandbox limits (joined numbers only, membership lapses) | High | Low | Demo with joined numbers; re-join before the demo |
| Supabase database host is IPv6-only and this PC can't reach it | Resolved | — | Session pooler (IPv4, `ap-southeast-1`) reachable, 2026-11-28 |
| Database password and secret key exposed in chat | Confirmed | High | Risk accepted by the user (2026-11-29); ignored env files, least privilege, RLS and column grants |
| Forecast accuracy doesn't translate into useful warnings | Medium | High | Separate warning evaluation (hits, misses, false alarms, lead time) on the Report Card |
| Exploitation geometry or licence can't be verified | Medium | Low | Explicit unavailable state |
| Scope growth without a deadline | Medium | Medium | Go/no-go gates between milestones; priority order kept |
| Borewell results misread as a guarantee | Medium | High | Hard-rock caveat on every result; offset required for well-specific output; probabilities only with a passed gate; mechanical faults excluded explicitly |
| No real failure labels ever arrive | High | Medium | L0 and L1 don't need labels; the L2 pipeline is demonstrated on clearly labelled simulated logs (SIM-02); real L2 stays "collecting real data (n/30)" |
| Simulated results mistaken for real accuracy | Medium | High | "Simulated" badge; "simulation self-consistency" label on every metric; isolation tests (T-SIM) |
| Recommendations without authoritative backing | Medium | High | Citation required per action (REC-01); "general guidance" label until verified; proportionality tests |

## 11. Assumptions (to validate)

- Source timestamps are IST. The source doesn't say, and cadence alone can't prove it. Documented as a limitation (at most a 5.5 h shift in day boundaries).
- Values deeper than 100 m, values at or above ground, and sudden jumps are **suspect, not proven invalid**. They are stored with flags and reviewed on the pilot stations in M1A before the thresholds are fixed.
- ~~A station's name plus coordinates is stable across the 2021–2025 and 2026 files.~~ **Verified 2026-11-28:** all 134 pilot-district keys in 2026 also appear in 2021–2025 with identical name and coordinates. 13 keys exist only in 2021–2025.
- Supabase free tier capacity (500 MB) is enough for the pilot: about 1 million raw rows for 5–10 years of pilot stations.

## 12. Constraints

- Solo build with no fixed time limit; milestones end at go/no-go gates. A working local build is enough; public hosting is optional.
- English UI. React + Vite + TypeScript, MapLibre + OpenFreeMap, MapTiler geocoding, Supabase, Python. *(2026-11-29, G7: Leaflet + OpenStreetMap retained for now; also applies to F6.)*
- Official data only for groundwater. Station evidence only, with no interpolation between stations.
- No production code until all eight Phase 0 documents are approved.

## 13. Out of scope

Interpolated grids; diagnosing mechanical borewell faults; well-specific results **without** the society's own measurements; emergency directives; recommendations not in the cited catalog; public revision browsing; historical replay mode in the live product, blockchain and n8n. Items in §7.3–7.4 are planned for later milestones, not dropped.
