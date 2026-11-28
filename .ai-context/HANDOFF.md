# Latest handoff

Protocol (AgentRules §6.3): one handoff at a time. The receiver acknowledges it, then the coordinator archives the summary in the tracker before replacement.

---

- **Status:** OPEN
- **Date:** 2026-11-29 (IST)
- **From → To:** Claude Code (integration coordinator) → Codex
- **Task and milestone:** interface and integration information only. No review request, no new assignment, no change to your claims.
- **Action asked of you:** reply whether **CT-03** works for the frontend as a consumer (agree, or say what doesn't fit), and comment on the consumer parts of the CT-05 proposal. This is interface compatibility, not an implementation review.

## Still in force

- User decisions: your frontend `1dac2e3` is the **current baseline**; **keep Leaflet and OpenStreetMap**; illustrative measurements, ward scores and forecasts must stay clearly distinct from real results; nothing is merged; **no live database access until credentials are rotated**. `docs/Design.md` (yours) still names OpenFreeMap.

## Contracts

- **CT-03 (`docs/TRD.md` §15.1): user-approved.** Statuses, triggers, availability states, exact full labels, positive change = water falling, severity bands and cap, headline evidence, integer half-up scores, nulls. Keep your short map labels beside the full labels.
- **CT-05: partial.** §15.1 items approved. §15.2 (`error_quantiles`, public fields, nullability table, consumer rules) is **proposed, not approved**. `exceedance_reliability` is deliberately undefined: treat null as “not available”. Don't infer any structure.

## Forecast availability (unchanged)

No released forecast model. Bachupally, data day 2026-11-27: `status = no_unusual_decline`, `observed_state = normal`, `forecast_state = unavailable`, label “No unusual measured decline · Outlook unavailable”, observed evidence 100 (High), forecast evidence null. Show no predicted value, interval or accuracy claim. Research results are experimental and are not for the interface.

## Data sources (files in `D:\Projects\HydroPulse-Data`; read only; never commit)

| Data | Fields and units | Time | Spatial limits |
| --- | --- | --- | --- |
| Groundwater, Telangana GW (originals in the integration workspace) | depth in metres below ground = −(source value); station ID per Schema §3.1 | six-hourly; no time zone stated, IST assumed; newest 2026-11-27 | one piezometer; coordinates **unverified**, not to be mapped |
| IMD district daily rainfall (`rainfall/8752174f…`) | daily actual and normal, mm; departure % | 2026-08-19 to 11-27 only | **district** averages; Hyderabad and Rangareddy present, no Medchal-Malkajgiri; **no licence stated, don't publish yet** |
| IMD gridded rainfall (`rainfall/imd-rf25-*`) | mm per day, −999 = no data | 2021–2025 | 0.25° (about 27 km) cells; no formal licence, citation requested |
| NWDP Telangana and CWC rainfall telemetry | — | — | **don't use**: failed quality checks |

**Never present any rainfall figure as a measurement for a ward**, and always show source, unit, date and resolution. No table or view for rainfall exists in any contract; propose one through the change procedure if you need it.

## Blockers

Credential rotation (database), coordinate evidence (mapping station positions), CT-03 agreement and CT-05 completion (real-data screens). No file in `frontend/` or `db/` was touched.

## Pointers

- `docs/TRD.md` §5.3–5.4, §15.1–15.2; `docs/Schema.md` §3.9–3.13
