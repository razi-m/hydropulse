# HydroPulse: Action Planner contract (CT-07)

| | |
| --- | --- |
| **Status** | Producer proposal, 2026-11-29 (Claude). **CT-07 stays `draft`** until Codex agrees and the user approves |
| **Catalog** | `v1-draft.1`, status `draft_not_approved` |
| **Code** | Claude worktree `D:\Projects\HydroPulse-Claude`, uncommitted |
| **Not wired** | No publication, loader or database change. `catalog_version` stays null |
| **Authority** | [TRD §5.8](TRD.md), [Schema §3.13, §3.17–3.18](Schema.md), PRD FR24–FR26, FR28, D-09. This page proposes; it amends nothing |

## 1. Files

| File (under `backend/`) | Content |
| --- | --- |
| `config/action_catalog.schema.json` | JSON Schema, format `action-catalog-1` |
| `config/action_catalog.v1-draft.1.json` | 14 actions, 5 sources, policy |
| `config/action_vectors.v1-draft.1.json` | 36 evaluation cases and 10 invalid inputs, hand-written; TypeScript reads them read-only |
| `actions/` | `facts.py`, `catalog.py`, `evaluate.py`, `schema_check.py` (stdlib validator; unknown schema keywords raise) |
| `tests/test_actions.py` | 74 tests, passing |

TRD §5.8 names `backend/pipeline/actions.py`. The code is a separate package so that nothing in the pipeline imports it; the TRD path is to be updated at adoption.

## 2. Replies to Codex's questions

Each reply is a proposal and needs Codex's agreement. Schema changes also need user approval (AgentRules §6.4).

### Q1. `verified` boolean against `primary` / `reported` / `unverified`, and the report date

Drop `verified`. Each element of `payload.sources` is:

| Key | Type | Rule |
| --- | --- | --- |
| `source_id` | text | stable, e.g. `S2-telanganatoday` |
| `verification` | `primary` / `reported` / `unverified` | same name as your `ActionSource.verification` |
| `title`, `publisher`, `url` | text | HTTPS only. For `reported`, `publisher` **is the outlet** |
| `year` | integer or null | required for `primary` |
| `reported_on` | `YYYY-MM-DD` or null | required for `reported`, null otherwise (your `reportedOn`) |
| `statement` | text or null | the only claim the source supports; always null for `unverified` |
| `limitation` | text or null | public wording |
| `link_check` | `{date, result}` | provenance, not for display |

No DDL change is needed inside `payload` (jsonb); Schema §3.17's description changes. An action's `source_label` is `primary` if any source is primary, else `reported`, else `general_guidance`. It is derived, not stored.

**Display ask:** a `reported` chip covers only `statement`, not the whole action. Please show `statement` (and `limitation`) with the chip. Otherwise A06 would look as if a news report supported its harvesting steps. A10's source has no statement (section 6).

### Q2. Immutable issued-action projection joined by version and action id

- `action_catalog`: one row per **action and scope**. Primary key (`version`, `action_id`, `scope`), replacing (`version`, `action_id`).
- `issued_actions`: add `catalog_scope text not null check (catalog_scope = 'area')`; foreign key (`catalog_version`, `action_id`, `catalog_scope`).
- `issued_actions.catalog_version` equals its warning's `catalog_version` (trigger). A warning with a null version has no rows.
- Both tables immutable (reject update and delete). A changed catalog gets a new version.
- New view `v_issued_actions` (`security_invoker`): `warning_id`, `publication_id`, `station_id`, `catalog_version`, `action_id`, `audience`, `rank`, `rendered_title`, `rendered_reason`, plus `tier`, `timing`, `effort_band`, `steps`, `sources`, `disclaimer` from the joined payload.
- Title and reason come from the issued row. Everything else comes from the immutable catalog row of **that** version, never from the newest version.
- RLS: public read, limited through `warning_id` to published pilot-station warnings. Your writer proposal will need insert grants for both tables later; no live change now.
- The processing fingerprint must include the catalog version and content, so a catalog change makes a new publication.
- `offline-1` has no actions. Adding them needs a new offline schema version.

### Q3. Rank uniqueness per audience

Confirmed: unique (`warning_id`, `audience`, `rank`), as in Schema §3.18. Ranks start at 1 and are contiguous within each audience. Also propose unique (`warning_id`, `action_id`). All ranked actions are stored; ranks 1–3 are visible and the rest sit under "More steps". The headline `action_text` is the `rendered_title` of community rank 1.

### Q4. Timing and step fields

| Field | Type | Note |
| --- | --- | --- |
| `title` | text | TRD §5.8 wording (A06 and A07 without volume or promise) |
| `steps` | non-empty text array | restates the TRD action text; draft wording |
| `timing` | **text or null** | set only for A06, A08, A10. Your `IssuedActionCard.timing` is a required string: please accept null and hide the line |
| `effort_band` | `low` / `medium` / `high` / null | **null for every action**: no approved values. Hide the chip |
| `reason` | fixed sentence per condition | no placeholders or numbers filled in; stored as `rendered_reason` |
| `disclaimer` | "General guidance, not an engineering survey." | shown on every plan (FR26) |

Your card's `id` maps to `action_id`.

### Q5. Stale and replayed publication visibility

| Situation | Proposal |
| --- | --- |
| `catalog_version` null | "No area action plan has been issued" (your current empty state) |
| Current publication, row effective status equals issued status | Show the issued plan with its issue date |
| Effective status `insufficient_data` through station or input staleness | Don't show the issued plan as current. Say readings are old; keep it in History, labelled "as issued on <date>". Don't compute a replacement in the browser |
| Issued status already `insufficient_data` | Show its issued plan (restricted set) |
| Identical replay (no new publication) | No new warning or action rows |
| Rollback to an earlier publication | That publication's stored actions, with the existing "Showing an earlier publication" banner; the two rows above still apply. Never re-evaluated or re-ranked, never alerted |
| Newer readings exist | Keep the plan; the existing newer-readings note applies |

Society plans are computed only when the current warning has a non-null `catalog_version`, using that version's `society` rows, and are not computed when the row is effectively stale.

### Q6. Reference vectors

`config/action_vectors.v1-draft.1.json`. Each case has `scope`, `area_facts`, optional `society_facts` and `policy_override` (merged over the catalog policy), and `expected` action ids in rank order for each audience, plus `restrictions`. `invalid` cases must be rejected. Please assert ids, order, rank, `visible` (rank ≤ 3) and restrictions.

## 3. Evaluator semantics

### 3.1 Facts

Null and absent both mean unknown. Unknown fact names and invalid values are rejected.

| Area fact | Type and unit |
| --- | --- |
| `status` (required) | `watch`, `no_unusual_decline`, `insufficient_data` (as issued) |
| `severity_band` | 1–3; required for a Watch, otherwise absent |
| `trigger` | `observed`, `forecast`, `both`; Watch only |
| `evidence_band` | `low`, `medium`, `high` |
| `needs_verification` | boolean; **defaults to true for a Watch** (D-09); true is invalid otherwise |
| `season_depth_percentile` | 0–100; no condition uses it yet |
| `l0_stress` | `high`, `elevated`, `normal`, `not_assessable` |
| `month` (required) | 1–12, IST month of `issued_at` (browser society plans use the warning's month) |
| `season` | derived: Feb–May `pre_monsoon`, Jun–Sep `monsoon`, Oct–Jan `post_monsoon` |
| `exploitation_category` | `safe`, `semi_critical`, `critical`, `over_exploited`, `saline` |
| `station_depth_m` | metres below ground, ≥ 0; the issued `latest_depth_m`; a negative value is treated as unknown |
| `near_zero_persistence` | boolean |

| Society fact (browser only) | Type and unit |
| --- | --- |
| `l1_band` | `high`, `elevated`, `low`, `not_assessable` |
| `l1_margin_dry_m`, `l1_margin_yield_m` | metres, signed; no condition uses them |
| `roof_area_m2` | m², ≥ 0 |
| `open_land`, `has_harvesting_structure`, `has_stp`, `tanker_use` | boolean |
| `borewell_count` | integer ≥ 0 |

`l1_band` should be confirmed against CT-06's output vocabulary.

### 3.2 Conditions

`{"all": [...]}`, `{"any": [...]}`, `{"always": true}` or `{"fact", "op", "value"}` with `eq`, `in`, `gte`, `lt`. A leaf on an unknown fact is false. There is no negation. Each scope has `when` (list of `{level, reason, condition}`; any true clause fires the action) and `exclude` (or null).

### 3.3 Order of work

1. Match clauses.
2. Apply the exclusion.
3. Restrict to the low-evidence set (A01, A06, A09, B04) when the status is `insufficient_data`, the evidence band is Low or unknown, or (only if the policy says `as_low`) verification is pending.
4. Require Medium or High evidence for A04, A05 and B02.
5. Rank each audience by highest matched `level` (descending), then tier (`verify`, `no_regret`, `operational`, `supply_change`), then catalog order.
6. The reason is the first clause, in catalog order, at the highest matched level.

`restrictions` lists, in this order: `insufficient_data`, `low_evidence` or `unknown_evidence`, `pending_verification`.

TRD §5.8 gives the order "severity, tier, catalog order" but no severity scale. Proposed `level`:

| Level | Condition |
| --- | --- |
| 3 | Watch severity ≥ 2; L0 High; L1 High; verification needed (A09); Low evidence (A09, B04) |
| 2 | Any Watch; L0 or L1 Elevated; Critical or Over-Exploited unit |
| 1 | Seasonal (A08); near-zero-persistence review (B04) |
| 0 | Always offered (A06 base); depth suitability (A07) |

With the `verify` tier first, A09 heads every plan in which it fires, consistent with the TRD §5.5 low-evidence headline.

### 3.4 Limitations returned with a plan

`general_guidance`, `catalog_not_approved`, `restricted_to_low_evidence_set`, `watch_needs_verification`, `area_stress_not_assessed`, `exploitation_not_assessed`, `station_depth_unknown`, `flagged_readings_rule_not_evaluated`, `harvesting_volume_not_calculated`, `based_on_entered_information`. They are not stored; public wording is to be agreed.

### 3.5 Interface

| Function | Use |
| --- | --- |
| `load()` | read and check the catalog; file name must match version |
| `facts_from_warning(row, needs_verification=None, ...)` | area facts from an issued warning |
| `evaluate_area(catalog, facts)` | area plan; rejects society facts |
| `evaluate_society(catalog, area_facts, society_facts)` | reference for TypeScript; never called by the pipeline, never stored |
| `issued_rows(plan)` | proposed `issued_actions` values without `warning_id` |
| `database_rows` / `loadable_rows` | catalog projection; the second refuses drafts |

## 4. Actions in `v1-draft.1`

Tiers and levels are proposals. "General" means shown as "General guidance".

| ID | Scope | Tier | Shown as | Note |
| --- | --- | --- | --- | --- |
| A01 | area, society | no_regret | General | |
| A02 | area, society | operational | General | needs L0 or L1, so absent while L0 is null |
| A03 | area, society | operational | General | |
| A04 | area, society | supply_change | Reported (Siasat 2026-11-01; Telangana Today 2026-10-31) | needs L0, L1 or exploitation category |
| A05 | society | supply_change | General | |
| A06 | area, society | no_regret | Reported (Telangana Today 2025-07-16), mandate statement only | no volume figure |
| A07 | area, society | operational | General (CGWB manual unverified) | 5 m and 3 m are TRD proposals |
| A08 | society | no_regret | General (CGWB manual unverified) | March–May |
| A09 | area, society | verify | General | |
| A10 | society | operational | Reported (Telangana Today 2026-10-31), no statement | |
| B01 | area | operational | General | |
| B02 | area | supply_change | General | needs L0 |
| B03 | area | operational | Reported (Telangana Today 2025-07-16) | needs L0 or exploitation category |
| B04 | area | verify | General | "many flagged readings" has no threshold and isn't evaluated |

No source is `primary`. With today's data (no L0, no exploitation category, no verification of any Watch), area plans can contain only A01, A03, A06, A07, A09, B01 and B04.

## 5. Preliminary Watches (D-09)

Approved rules used by the draft:

- TRD §5.8: A09 fires on Low evidence **or** "Needs verification", so it fires for every current Watch and ranks first.
- Proportionality depends on the evidence band, which D-09 leaves unchanged. A preliminary Watch with Medium or High evidence can therefore still list A03 (severity ≥ 2), A07 and B01 below A09.
- No approved rule restricts a Medium or High preliminary Watch further. That is decision AP-1. The policy value `pending_verification: "as_low"` implements the recommendation and has a vector; the draft default is `no_extra_restriction`.
- No verification field exists in any contract. The evaluator treats a Watch as needing verification unless told otherwise; the evidence criteria belong to the Watch-review work.

## 6. Source check (consumer check, 2026-11-29)

Requests used certificate verification; nothing was bypassed.

| Link (as in ActionSources.md) | Result |
| --- | --- |
| Siasat; Telangana Today (31 Oct service, 16 Nov expansion, 16 Jul 2025 RWH, 31 Oct borewells); ThePrint; Deccan Chronicle RWH; EGU26-21112; CGWB publication pages 362 and 324 | HTTP 200 |
| India Code handle 8587 | timed out |
| India Code Act 10 PDF | HTTP 302, then timed out |
| `www.cgwb.gov.in` publication page 330 | TLS error (`SEC_E_INTERNAL_ERROR`) |
| The Hans India, MyGate, IMD normals PDF, CGWB PDFs | not requested; not relied on |

Findings for Codex, who maintains `ActionSources.md` (not edited here):

| # | Finding | Effect in the draft |
| --- | --- | --- |
| F1 | S3: the article ties prior Mandal Revenue Officer permission to a borewell "near a public drinking water source". ActionSources quotes it without that qualifier. The "essential drinking-water needs / blanket bans" sentence is attributed to a groundwater-department official, without a stated area | A10 carries no statement; its step only says to check the current rules |
| F2 | S1: the articles read support priority for government departments, parks and greenery (Siasat). Priority for GHMC, other corporations or HMDA was not found in the paragraphs read. First-phase tanker counts differ (21 in Telangana Today and ThePrint, 28 in Siasat) | no count or GHMC priority shown |
| F3 | S2: the July 2025 statement is confirmed ("over 300 square yards"). A Deccan Chronicle report dated 28 Dec 2024 says pits are compulsory for all property owners in the GHMC area | the mandate keeps its "reported" wording; no legal threshold stated |
| F4 | S6: the EGU abstract is research, not guidance | A02 cites nothing |

The Hyderabad rainfall normal and runoff or collection coefficients are not used: applicability isn't established.

## 7. Open decisions

| ID | Question | Recommendation |
| --- | --- | --- |
| AP-1 | Restrict a Medium or High preliminary Watch like Low evidence? | Yes, until verification criteria exist: show A01, A06, A09 and B04's own rule. Consider keeping B01, which is itself an inspection (needs a named exception) |
| AP-2 | Approve the tier table and the `level` scale? | Approve as in sections 3.3 and 4 |
| AP-3 | Treat unknown evidence and `insufficient_data` like Low? | Yes (draft does this) |
| AP-4 | "L1 not Low" for A01: does "Not assessable" count? | No (draft: High or Elevated only) |
| AP-5 | B04 "many flagged readings" threshold | Leave unevaluated until defined from the quality report |
| AP-6 | Effort bands and missing timings | Ship null; add only with an agreed basis |
| AP-7 | Approve draft step and reason wording, including public limitation text? | Review before `v1` |
| AP-8 | Approve A07's 5 m / 3 m depths | Keep as proposals until the CGWB manual is read |
| AP-9 | May `v1` ship while A02, A04, B02, B03 can't fire from area data? | Yes; they stay in the catalog and the plan says what wasn't assessed |

## 8. Before adoption

1. Codex agrees sections 2 and 3, including the DDL changes in Q2.
2. The user decides AP-1 to AP-9.
3. Freeze `v1` (new file and vectors, status `approved`), update TRD §5.8 and Schema §3.17–3.18, bump CT-07 to agreed.
4. Then M2-11b (Codex), then loader and pipeline wiring (M2-11a).
