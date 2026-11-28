# HydroPulse: User Flows

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28).** Post-approval amendments 4.1 are listed in [TRACKER.md](TRACKER.md). |
| **Date** | 2026-11-28 |
| **Depends on** | [PRD](PRD.md), [TRD](TRD.md) |

Flows marked **(M3)** arrive with the personalization milestone. Everything else is part of the groundwater MVP (M1–M2).

## 1. Entry points

| Entry | Lands on |
| --- | --- |
| App URL `/` | Map tab, Hyderabad-wide view, warning layer, no area selected |
| Shared link `/?area=<id>` | Map centred on the area, details open |
| Shared link `/history?area=<id>` | History tab filtered to the area |
| `/report` | Model Report Card |
| `/saved` (M3) | Saved Areas (asks for sign-in if needed) |
| WhatsApp alert (M3) | Self-contained message. A link appears only if a public app URL is configured, since `localhost` won't open on a phone. |

## 2. Navigation

```mermaid
flowchart TB
  NAV{{Tab bar}}
  NAV --> MAP[Map tab]
  NAV --> HIS[History tab]
  NAV --> REP[Report Card]
  NAV -.M3.-> SAV[Saved Areas tab]
  MAP --> TOG{Map / List toggle}
  TOG --> MAPV[Map view]
  TOG --> LISTV[Ranked list view]
  MAPV -->|tap pin| DET[Area details\npanel or bottom sheet]
  LISTV -->|select row| DET
  DET -->|View history| HIS
  DET -.M3.->|Save area| SAVEFLOW[Save flow]
  DET -->|×| MAPV
  MAPV --> LAYER{Layer switch}
  LAYER --> WARN[Warning layer]
  LAYER --> EXP[Exploitation layer]
  EXP -->|tap unit| POP[Popup: category, extraction %, year, source]
```

- **Desktop:** tabs in the top bar. Details open in a **non-modal** right-hand panel (400 px): the map stays interactive, and focus moves to the panel heading but isn't trapped.
- **Phone:** tabs in a bottom bar. Details open in a **modal** bottom sheet (half height, can be dragged to full) that traps focus until it's closed.

The Saved Areas tab appears once M3 ships.

## 3. Onboarding (first visit)

There's no account and no tutorial wall. On first visit, a dismissible one-line banner says: "HydroPulse shows groundwater warnings from official monitoring stations. Tap a pin or search your area."

The "How to read this" link explains:
- the statuses and the decision table in plain words;
- observed vs forecast;
- that **evidence quality is not a probability**;
- that a station describes the ground near it, not any specific building.

Dismissing the banner is remembered in `localStorage`.

## 4. Find an area

```mermaid
flowchart TB
  A[Map opens: Hyderabad view] --> B{How does the user look?}
  B -->|types in search| S[Station-name matches first\n+ MapTiler place suggestions]
  B -->|Use my location| G{Permission?}
  B -->|pans/taps a pin| P[Pin selected]
  G -->|granted| L[Centre on position]
  G -->|denied / unavailable| GD[Toast: 'Location unavailable, search instead'\nfocus moves to search]
  S -->|picks station| P
  S -->|picks place| C[Centre on place]
  S -->|MapTiler fails or no key| SF[Station-name search still works\nnote: 'Place search unavailable']
  L --> N{Monitored station within 3 km?}
  C --> N
  N -->|yes| NEAR[Show 'Nearby monitoring stations' suggestions\nwith distances; user picks one]
  N -->|no| OUT[Banner: 'No monitoring station near here.\nNearest: X (4.2 km), Y (5.1 km)'\nmap stays centred on the place]
  P --> DET[Area details]
  NEAR -->|user picks| DET
```

Nearby stations are **suggestions, not coverage**. HydroPulse doesn't open them automatically or claim they represent the searched place, and it never borrows status from a neighbouring station. The 3 km radius is a proposal.

## 5. Read area details

Content order:

1. Area name, district, status chip with text (e.g. **Watch · Observed and forecast decline**). For stale stations: **Insufficient data · No new readings since 12 Nov 2026**.
2. Suggested action (one sentence).
3. Latest reading and the daily median used by the model, as two labelled lines: "Latest reading: 74.62 m below ground · 27 Nov 2026, 18:00" and "Daily median used for the warning: 74.55 m · 27 Nov 2026" *(illustrative)*.
4. Observed change: "+1.2 m deeper over 14 days since 13 Nov 2026 (95th percentile for this time of year, 3 past years)" *(illustrative)*. If the baseline is 12–16 days away, the actual duration is stated.
5. Outlook: the **day-14 endpoint only**, "Expected by 11 Dec 2026: 75.6 m (interval 75.1–76.2 m)" *(illustrative)*. Or "Outlook unavailable" with the reason (did not beat the simple benchmark, implausible forecast, not enough history), or "Outlook expired" after the target day.
6. Evidence quality **at issue**: "Evidence quality 78/100 · High (at issue) · weakest: gaps in recent readings" *(illustrative; 78 is High, 50–74 is Medium)*. Shown separately, never merged:
   - the live age of the data ("Latest measurement: 1 day ago");
   - the actual missing count ("6 of the 28 days to 27 Nov had no valid reading").
   
   When both triggers are active, both scores are shown.
7. Station and source, with separate freshness lines:
   - "Latest measurement: 27 Nov 2026"
   - "Warning based on readings up to: 27 Nov 2026"
   - "Last successful import: 28 Nov 2026"
   - "Last refresh attempt: 28 Nov 2026 (succeeded)"
   
   If the station has newer readings than the warning, a note says so. If the current publication was rolled back, a banner says "Showing an earlier publication (issued <date>)".
8. Buttons: **View history**, **Save area** (M3), **Close (×)**.

```mermaid
flowchart TB
  D[Details open] --> STALE{Station stale, or warning inputs\n> 7 days old, or no valid readings?}
  STALE -->|yes| ID1[Insufficient data\nlast reading + date kept\nlast issued warning only in History]
  STALE -->|no| T{Decision table\nTRD §5.3.4}
  T -->|either trigger unusual| W[Watch chip + trigger label + action]
  W --> EQ{Evidence band}
  EQ -->|Low| WL[Severity colour, dashed outline\n'Needs verification']
  EQ -->|Medium/High| WN[Normal Watch display]
  T -->|normal + normal| OK[No unusual decline detected\nmeasured or forecast]
  T -->|normal + unavailable| OK2[No unusual measured decline ·\nOutlook unavailable]
  T -->|unavailable + normal| OK3[No unusual decline in the forecast ·\nMeasured evidence unavailable]
  T -->|both unavailable| ID2[Insufficient data + reason]
```

Closing with × (or Esc) returns focus to the pin or list row that opened it and keeps map position, zoom and layer.

## 5a. What to do: the Action Planner (M2)

A "What to do" section sits in area details, right after the status:

- **Up to 3 ranked community actions**, each with:
  - title;
  - one-line reason built from the facts ("because groundwater here is deeper than in 90% of past late-Novembers");
  - timing ("before June");
  - effort band;
  - source chip (official source name, or "General guidance");
  - expandable steps.
- **"More steps"** reveals the rest.
- **Area borewell stress** (L0): "Borewell stress near this station: Elevated". The reason is shown, plus a link "Check my borewell" (M2B).
- **Low evidence:** the plan shows only monitoring, verification and no-regret steps, with the note "Evidence is weak here, so we only suggest low-cost, no-regret steps."
- **Footer:** "General guidance, not an engineering survey."

## 5b. Check my borewell (M2B)

```mermaid
flowchart TB
  D[Area details] --> B[Check my borewell]
  B --> F[Form: pump depth*, water-struck depths,\nown resting level + date, pumping level,\nneed, pumping hours, sump]
  F --> PRIV[Note: 'Saved only on this device.\nNothing is sent to our servers.']
  F --> V{Inputs valid?\npump < drilled depth, numbers in range}
  V -->|no| FE[Inline errors]
  V -->|yes| O{Own resting level\nwithin ±3 days of a station reading?}
  O -->|no| CTX['Station-level context only':\nstation level and trend vs your depths\n+ how to measure your resting level]
  O -->|yes| G{Station forecast\npassed its gate?}
  G -->|yes| R[Margins now and at day 14\nChance of reaching dry-risk / yield-risk depth\n'based on N past forecast errors'\nRisk band High / Elevated / Low]
  G -->|no| RM[Margins now; no probability\n'Forecast not reliable for this station']
  R --> W[If the recent rate continued:\n~N days to dry-risk depth, or 'more than 60 days']
  RM --> W
  R --> SA[For your society: tailored actions\nharvesting volume, recharge pit suitability,\ntanker planning, survey before deepening]
  RM --> SA
  CTX --> SA
  SA --> DEL[Delete my borewell data]
```

**Every result shows:**
- the hard-rock caveat ("Wells in hard rock depend on fractures; your well can behave differently from the station");
- unknown drawdown, if not entered;
- "Mechanical faults aren't covered".

The risk band uses text and shape, not colour alone. In M3, signed-in users can save the profile to their account and log dry or low-yield episodes. Each of those needs its own consent.

## 6. Ranked list

- Sort order: effective status group (Watch → Insufficient data → No unusual decline), then severity band (descending), then evidence quality (descending).
- Each row shows the area name, status text, trigger, severity band, evidence band, area borewell stress and latest measurement date.
- A "Show water-board actions" toggle adds each area's B-actions under its row (e.g. "Prioritise field inspection of borewell yields"). This is the "which areas need action first" view for authorities.
- Arrow keys move between rows; Enter opens details.
- The list works without map tiles. If the map fails to load, a banner offers "Open list view".

## 7. History

```mermaid
flowchart TB
  H[History tab] --> AS{Area chosen?}
  AS -->|no| PICK[Area picker + date range\nempty state: 'Choose an area to see its history']
  AS -->|yes, from 'View history'| FEED
  PICK --> FEED[Dated feed, newest first]
  FEED --> E1[Measured change entries]
  FEED --> E2[Issued outlooks]
  FEED --> E3[Issued warnings exactly as shown then\n'Issued <date> from measurements up to <date>']
  FEED --> EXP[Expand: baseline, values, percentile,\nreference years, model version, source snapshot date]
  FEED --> TBL[Readings table: daily median depth,\nreadings count, flagged count]
  FEED --> CH[Depth chart: deeper is lower,\ngaps shown as breaks]
```

The default range is the last 90 days. If the range has no data, the tab shows "No readings in this period" with the station's first and last measurement dates.

## 8. Sign in and save an area (M3)

```mermaid
sequenceDiagram
  actor U as User
  participant FE as Web app
  participant SA as Supabase Auth
  participant TV as Twilio Verify
  U->>FE: Tap 'Save area' (or open Saved Areas)
  alt not signed in
    FE->>U: Phone sheet (+91 fixed)
    U->>FE: Enter number
    FE->>SA: signInWithOtp(phone)
    SA->>TV: Start verification
    TV-->>U: SMS code (trial: verified numbers only)
    U->>FE: Enter 6-digit code
    FE->>SA: verifyOtp
    alt valid
      SA-->>FE: Session
    else invalid / expired
      FE->>U: 'Code incorrect or expired' + Resend (60 s cooldown)
    end
  end
  FE->>FE: Insert saved_areas row (RLS: own user)
  FE->>U: Toast 'Saved'; button becomes 'Saved ✓ · Remove'
```

**Two separate verifications (M3):**
- A **Supabase test number** with a fixed code proves the UI flow and session handling. It sends no SMS.
- **Real SMS delivery** is verified separately with a Twilio Verify trial number that's been verified as a caller ID. Each result is recorded on its own; a test-number pass never counts as proof of SMS delivery.

Error paths:
- An invalid number format gets an inline message.
- If the provider fails: "We couldn't send a code. Try again later." On the trial account, numbers that aren't verified fail, so the demo uses Supabase test numbers.
- Rate limits: "Too many attempts. Wait a few minutes."

Public features keep working throughout. After sign-in, the user returns to the action they started.

## 9. WhatsApp alerts (M3)

```mermaid
flowchart TB
  S[Saved Areas tab] --> T{WhatsApp alerts on?}
  T -->|off| ON[Consent text shown: what is sent, how often,\nhow to stop · join-code instructions] --> OPT[opt-in + consent_version + consent_at]
  T -->|on| OFF[Toggle off → opt-in false]
  P[Pipeline publishes] --> NW{Saved area newly on Watch\nand not stale?}
  NW -->|yes| PEND[Record 'pending'] --> SEND[Send via Twilio]
  NW -->|no| SKIP[No message]
  SEND --> R{Result}
  R -->|ok| SENT[sent]
  R -->|definite error| FAIL[failed: retried at most twice]
  R -->|crash / no answer| UNK[unknown after 30 min:\nnever auto-resent]
  SENT --> STAT[Saved Areas shows 'Last alert: sent 28 Nov']
  FAIL --> STAT2[Saved Areas shows 'Last alert failed: join the sandbox again']
```

"Newly on Watch" means the area wasn't on Watch, or was in a lower severity band, in the previous current publication.

## 10. Saved Areas (M3)

- Lists saved areas with their current effective status, ordered like the ranked list. Tapping one opens the Map with its details.
- Remove with undo (toast "Removed · Undo" for 5 s).
- WhatsApp opt-in with consent text, and the last alert status (from the owner-only status view).
- **Sign out** and **Delete my account** at the bottom. Deletion asks for confirmation, records the request, and removes the account and saved data on the next pipeline run.
- Empty state: "No saved areas yet. Open an area on the map and tap Save."

## 11. Report Card

- Per station: day-14 MAE for XGBoost, persistence and same-period-last-year, the MAE ratio with its bootstrap interval, the number of non-overlapping evaluation cutoffs, interval coverage, and the gate result with its reason. **Stations that failed are listed too.**
- Warning evaluation: hits, misses, false alarms and lead time of the forecast trigger.
- Limitations: coordinate conflicts (unverified stations list), gaps, the time-zone assumption, flagged readings, and the "retrospective (latest-revision data)" label.

## 12. Error flows and edge cases

| Situation | Behaviour |
| --- | --- |
| Supabase unreachable | Banner "Live data unavailable. Showing historical example from <date>." Bundled snapshot, clearly labelled; sign-in and save disabled |
| Map tiles fail | Banner and a list-view suggestion; the list is fully functional |
| MapTiler fails or no key | Station-name search still works; note under the search box |
| Last refresh attempt failed | Freshness lines show the failed attempt and the last success separately |
| Source unchanged for weeks | "Last successful import" stays old while "Last refresh attempt" is recent; stations go stale by measurement date |
| Station stale (> 7 days) | Insufficient data, computed live; last reading and date shown |
| Warning inputs > 7 days old (e.g. after rollback) | Insufficient data ("Latest warning was based on readings from <date>"); newer-readings note if applicable |
| Outlook past its target day | "Outlook expired"; visible only in History |
| Rolled-back publication | Banner "Showing an earlier publication (issued <date>)"; no alerts |
| Station with no valid readings | Insufficient data, "No valid readings yet" |
| No seasonal history | Readings shown; "Not enough past years to judge whether this decline is unusual" |
| Forecast gate failed / implausible | Outlook unavailable with the reason; observed trigger still evaluated |
| Coordinates unverified | Not on the map; listed on the Report Card |
| Outside coverage | Map stays at the searched place; nearby stations offered as suggestions |
| Session expired while saving (M3) | Re-prompt for OTP, then complete the save |

## 13. Success paths (demo script)

1. Open the map, switch to the list, and open Bachupally.
2. Read the status, action, observed change, day-14 outlook and evidence quality. Open View history and expand an issued warning.
3. Switch to the exploitation layer and tap a unit (or show its "unavailable" state).
4. Open the Report Card: XGBoost vs persistence, including any failures, and the warning evaluation.
5. (M3) Sign in with a test number (UI flow), save the area, turn on WhatsApp alerts, and show an alert from a pipeline run. Real SMS delivery is shown separately, if verified.

The demo uses whatever the real evaluation produces. If Bachupally's forecast fails the gate, the demo shows the observed-only warning and the failure on the Report Card.
