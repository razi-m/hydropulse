# HydroPulse: M2 preparation

| | |
| --- | --- |
| **Status** | Preparation only, 2026-11-29 (Claude). **M2 is not approved to ship.** Nothing here is wired into the publication; `l0_stress` stays null. |
| **Code** | Claude worktree (`D:\Projects\HydroPulse-Claude`), uncommitted |
| **Not changed** | `payload.py`, TRD, Schema, `ActionSources.md`, database |

## 1. What was prepared

| Item | File | State |
| --- | --- | --- |
| L0 level as a pure function | `ml/hydropulse_ml/l0.py` | **Unapproved proposal.** Not imported by the pipeline (a test checks this) |
| Shared vectors | `backend/config/l0_vectors.proposal-1.json` | 21 level cases, 7 invalid inputs, 11 percentile cases (hand-written) |
| Tests | `ml/tests/test_l0.py` | 42 passed, 1 strict expected failure (section 2) |
| Action catalog schema file | not written | TRD §5.8 doesn't define enough (section 4) |
| Exploitation sources | section 3 | Mandal categories found; geometry not verified |

## 2. Seasonal depth percentile (TRD §5.7.3)

> Update 2026-11-29: the early-January defect described below is fixed (`6d5309e`). Current L0 work: [L0AndWatchReview](L0AndWatchReview.md); exploitation: [ExploitationData](ExploitationData.md).

`season_depth_percentile` in `backend/pipeline/payload.py` matches the TRD on mid-rank ties (ties are defined in §5.3.3, reused here), the inclusive ±15 days, prior calendar years only, the 29 February anchor and "null below two prior years".

**One divergence (defect in Claude's code, not fixed here).** For t0 in early January (about 1–15 January), the loop stops at the season instance of the previous year, so 21–31 December of the previous year are skipped although they are prior-year days inside the window. Vector "early January includes late December of the previous year": expected 66.7, current result 100.0. `watch.reference_changes` handles this by also visiting t0's year. Proposed fix: loop `range(first_year - 1, t0.year + 1)` and count each value under `min(year, t0.year - 1)`. The expected failure is strict, so the test must be updated with the fix. The fix changes stored values, so bump the payload or rule version in the processing fingerprint.

| Edge case | Current behaviour | Note |
| --- | --- | --- |
| Minimum number of values | Two values from two years are enough | §5.7.3 sets only the year rule; §5.3.2's 10-value rule is written for changes (P2) |
| One season wrapping New Year | Counts as one year | Same convention as the Watch rule |
| Current-year days | Excluded, including early January for a late-December t0 | Matches "prior-year" |
| t0 present but missing | Returns 0.0 | Unreachable today (`last_valid_index`); a guard returning null is advisable |
| t0 outside the series, or empty series | `KeyError` or `TypeError` | The pipeline returns before calling it for an empty series |
| Stale station | Still computed | Consumers must apply effective status (P3) |
| Rounding | One decimal, matching `numeric(5,1)` | P4 |
| Long-term decline | A very small deepening can reach 100 | No minimum depth difference is specified (P2) |

## 3. Exploitation categories (M2-06a, CT-08)

### 3.1 Verified in primary documents

From *Dynamic Ground Water Resources of Telangana State, 2025* (Telangana Ground Water Department and CGWB, December 2025), read as extracted text:

- **Assessment year:** GWRA-2025, as on May 2025 (base year 2024-25).
- **Finest unit with a category:** mandal. 620 assessment units. The report says resources are computed by watershed and village, then apportioned to mandals.
- **Labels and stage of extraction:** Safe (up to 70%), Semi-critical (above 70% to 90%), Critical (above 90% to 100%), Over-Exploited (above 100%). Saline exists as a category; Telangana has none. Inclusive bounds are inferred: the text extraction dropped the "≤" signs.
- **State counts:** 473 safe, 105 semi-critical, 19 critical, 23 over-exploited. The CGWB national block-wise list gives the same four totals for Telangana.

| Pilot district | Units | Over-exploited | Critical | Semi-critical | Safe |
| --- | --- | --- | --- | --- | --- |
| Hyderabad | 16 | Charminar, Amberpet, Golkonda, Asifnagar, Saidabad, Khairatabad, Ammerpet, Himayatnagar | Maredpally, Bandlaguda, Bahadurpura, Musheerabad, Nampally, Shaikpet, Secunderabad | Tirumalgiri | 0 |
| Medchal Malkajgiri | 15 | Balanagar, Kukatpally, Quthbullapur, Malkajgiri | Muduchinthalapally, Keesara, Bachpalle | Alwal, Medchel, Ghatkesar | 5 |
| Rangareddy | 27 | Chowdergudem, Hayathnagar, Serilingampally, Saroornagar | none | 9 | 14 |

Spellings are the report's.

Cautions:

- **Percentage per unit:** the report's resource annexures are state and district level. Mandal percentages appear only in the 2024-to-2025 comparison, which covers a subset of units. FR18 asks for the percentage, so IN-GRES or another per-unit official table is still needed.
- **Quality of the PDF:** the resource-volume columns of the summary table and the §6.4 text look inconsistent with each other. In the national list's extracted text the district column is shifted at some district boundaries (source or extraction, not checked). Any ingest needs row-count and per-district total checks and a manual check against the page images.
- **News reports differ** from the official list (for example The Hans India, 4 June 2026, names Malakpet as critical and three over-exploited Rangareddy mandals). Use the official report only.
- **A station's mandal is not its name.** Assigning a station to a unit needs geometry and an independently confirmed position (D5). "Bachpalle" must not be attached to the Bachupally station by name.

### 3.2 Geometry and terms

| Question | Finding |
| --- | --- |
| Geometry in the report | Map images only |
| Mandal boundaries | The [AIKosh listing](https://aikosh.indiaai.gov.in/home/datasets/details/telangana_district_and_mandal_geospatial_shapefiles.html) (Open Data Telangana) states Government Open Data License India, 632 mandals, download after a form. Read as a page summary; **not downloaded** |
| Other leads | [TGRAC datasets page](https://tgrac.telangana.gov.in/trac/geoscience-datasets.php) lists an administrative layer without format or licence. A [GitHub copy](https://github.com/gggodhwani/telangana_boundaries) is unofficial (search summary only) |
| Unit match | 632 boundaries against 620 assessment units: a reviewed name crosswalk is required. Vintage of the boundaries unverified |
| Reuse of CGWB material | [CGWB website policies](https://cgwb.gov.in/en/website-policies): free reproduction without specific permission, if accurate, not misleading, source prominently acknowledged; third-party copyright excluded |
| Open point | The report is joint with the Telangana Ground Water Department. Its own terms are unverified (site unreachable). No rights statement was found by text search of the report |

**Conclusion:** categories are verifiable at mandal level; geometry is not yet verified. Under the current rule (DECISIONS: mandal if geometry and terms are verified, otherwise district, otherwise unavailable) the layer is **unavailable** today. A district fallback also needs district geometry, and an official district category isn't the same thing as a count of mandal categories.

### 3.3 Sources and access

| Source | Result |
| --- | --- |
| [Publication page](https://cgwb.gov.in/cgwbpnm/public/publication-detail/2123), [report PDF](https://cgwb.gov.in/cgwbpnm/public/download/2123) | Read |
| [Block-wise categorisation, GWRA-2025](https://cgwb.gov.in/cgwbpnm/public/uploads/documents/1767356717630008751file.pdf) | Read |
| [CGWB assessment page](https://cgwb.gov.in/en/ground-water-resource-assessment-0) | Read |
| [IN-GRES](https://ingres.iith.ac.in/home) | Host didn't resolve |
| [Telangana GWD](https://gwd.telangana.gov.in/) | Connection failed |
| pib.gov.in, jalshakti-dowr.gov.in, data.opencity.in, data.gov.in | HTTP 403; not retried or bypassed |

The built-in fetch tool rejected the cgwb.gov.in certificate chain. The pages were then fetched with Windows `curl`, which verifies certificates against the operating system store; verification was never disabled. Downloads and checksums: `D:\Projects\HydroPulse-Data\research\m2\` (about 12 MB, `provenance.txt`).

## 4. Action Planner producer requirements (CT-07)

### 4.1 Already specified

| Area | Specification |
| --- | --- |
| File | `backend/config/action_catalog.<version>.json`; immutable per version; loaded into `action_catalog` |
| Columns | `version`, `action_id`, `scope` (`area`, `society`), `audience` (`community`, `water_board`), `tier` (`verify`, `no_regret`, `operational`, `supply_change`), `payload` |
| Payload | title, steps, reason template, timing, effort band, conditions, exclusions, sources `{title, publisher, year, url, verified}` |
| Area facts | status, trigger, severity, evidence band, seasonal depth percentile, L0 level, season (Feb–May, Jun–Sep, Oct–Jan), exploitation category, station depth to water |
| Society facts | L1 band and margins, roof area, open land, existing harvesting or pit, STP, tanker use, number of borewells |
| Ranking | most severe triggering condition, then tier (verify, no-regret, operational, supply change), then catalog order; at most 3 shown plus "More steps"; top area action is the headline |
| Proportionality | Low evidence: only A01, A06, A09, plus B04; A04, A05, B02 need Medium or High; no A07 on a shallow water table; no promised outcome; general-guidance statement on every action |
| Issued rows | `warning_id`, `catalog_version`, `action_id`, `audience`, `rank` (unique per warning and audience), `rendered_title`, `rendered_reason` |

### 4.2 Gaps that block a schema and evaluator

1. No grammar for conditions and exclusions (operators, boolean nesting, missing facts).
2. No machine names, types or units for facts; no encoding for season, categories or margins.
3. No tier for each action (only partly implied by the proportionality rules).
4. Effort-band values, timing format and reason-template placeholders are undefined.
5. Sources: Schema has `verified: bool`; TRD and ActionSources use `primary` / `reported` / `unverified`, and `reported` needs outlet and date, which have no fields.
6. One `scope` per row, but several actions fire on both area and L1 facts; A05, A08 and A10 read "community (society scope)".
7. "Most severe triggering condition" has no severity order across status, L0, L1 and exploitation conditions.
8. A06 "always offered": behaviour for insufficient data or a null evidence band; which evidence band drives proportionality.
9. B04 "many flagged readings" has no threshold; the near-zero-persistence flag has no fact name.
10. A02, A07, A10, B01 and B03 say nothing about Low evidence in their own rows; the hard rule excludes them. State that the hard rules override rows.
11. Whether "at most 3" and the headline apply per audience.

A JSON Schema written now would invent items 1–5, so none was added.

### 4.3 Source status per action (from ActionSources.md, REC-01 pass 1)

| Actions | Recorded status | Display today |
| --- | --- | --- |
| A04 (S1), A06 mandate only (S2), A10 (S3), B03 (S2) | `reported` | "Reported by <outlet>, <date>" |
| A02 (S6), A07 and A08 (S4) | `unverified` | "General guidance", no numbers |
| A01, A03, A05, A09, B01, B02, B04 | no source recorded | "General guidance" |
| Any | `primary`: **none** | — |

The A06 volume stays hidden (S7). No "approved" status beyond these levels is recorded. Claude's consumer check of the cited evidence is still due before M2-11a uses it.

## 5. Decisions needed

| # | Question | Recommendation |
| --- | --- | --- |
| P1 | Approve the L0 table and its P90 / P75 / severity ≥ 2 thresholds? | Don't approve yet. Run the §5b check (share of station-weeks per level, none above 70%) on qualified stations, then decide |
| P2 | Minimum values, or minimum depth difference, for the seasonal percentile? | Require 10 values, as for changes, and report how many stations that removes. Add no depth margin until that report exists |
| P3 | Precedence and staleness | Not assessable wins over a Watch lacking a percentile (the Watch itself stays visible). Store the level at issue; consumers show not assessable when the effective status is insufficient data |
| P4 | Which percentile do thresholds use? | The stored one-decimal value, so every consumer can reproduce the level |
| P5 | Severity for "High" | The capped band: a capped small-sample Watch shouldn't become High through severity |
| P6 | Missing, stale or saline exploitation category | Never raises or lowers a level; record that it wasn't evaluated and show the assessment year when it was. Decide separately how old an edition may be (proposal: only the latest published edition) |
| P7 | Current Watch with insufficient history, or a deep level with insufficient data | Keep not assessable. Show the percentile as a fact only if the user approves that display |
| P8 | Fix the early-January divergence | Yes, as a small Claude task before M2-10 |
| P9 | Exploitation layer for M2 | Ship the explicit unavailable state unless geometry, crosswalk and a per-unit percentage are all verified. Authorize obtaining the official boundary file (the user submits any form) |
| P10 | May the mandal category be used without polygons, through a manually cited station-to-mandal assignment? | Not for M2. It needs the same confirmed position as D5 |
| P11 | CT-07 condition format | A small declarative form: `{"all": [...]}`, `{"any": [...]}`, leaves `{"fact", "op", "value"}` with `eq`, `in`, `gte`, `lt`; a missing fact makes a leaf false; exclusions and proportionality are applied after conditions and always win |
| P12 | CT-07 sources, scope and tiers | Replace `verified` with `level` (`primary`, `reported`, `unverified`) plus `outlet` and `date` for reported (Schema change, Codex agreement). One catalog row per action and scope. The user approves an explicit tier table; suggested starting point: A09, B04 verify; A01, A06, A08 no-regret; A02, A03, A07, A10, B01, B03 operational; A04, A05, B02 supply change |

## 6. Coordination with Codex (information only, not a handoff)

- REC-01, REC-02, BW-R1 and BW-R2 stay Codex's. Nothing here repeats or edits that research.
- Section 3 is M2-06a work (Claude). For CT-08 (coordinator: Codex): `geometry_geojson` is not null, so "unavailable" means no rows; `category_code` is mentioned in Schema §3.14 notes but isn't listed as a column; `extraction_pct` may be unknown for most units; the id needs a stable unit-name crosswalk. Suggested codes: `safe`, `semi_critical`, `critical`, `over_exploited`, `saline`.
- The Design §2.3 legend labels are placeholders; the verified labels are in §3.1.
- Possibly useful for S4 and S5: cgwb.gov.in opened with Windows `curl` and normal certificate verification. The manual and master plan were not fetched here.
- CT-07 changes (P11, P12) need the contract procedure and Codex's agreement.

## 7. Blockers

Approval of L0 thresholds (P1); official boundary file, crosswalk and per-unit percentages; confirmed station positions (D5); Telangana GWD reuse terms; CT-07 and CT-08 agreement; no `primary` action source.
