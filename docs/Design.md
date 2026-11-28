# HydroPulse: Design

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28).** Post-approval amendments 4.1 are listed in [TRACKER.md](TRACKER.md). |
| **Date** | 2026-11-28 |
| **References** | JalDrishti page and layer concept (`research.md` §8); [Neer Vazhvu map screenshot](reference/neer-vazhvu-map-reference.png), used for mood only (dark basemap, coloured station pins, compact floating legend). HydroPulse uses its own components, palette and copy. |

## 1. Principles

1. **The warning comes first.** Every view leads with status and action, then the evidence.
2. **Never colour alone.** Each status has a text label, an icon shape and, where relevant, a line style.
3. **Missing data looks different from safe.** "Insufficient data" is hatched grey; unmonitored places have no pin at all.
4. **Show where the evidence comes from.** Station name, measurement date and source are always one tap away.
5. **The map stays put.** Panels overlay it; closing them keeps position, zoom and layer.

## 2. Colour

Dark UI on a dark basemap (OpenFreeMap "dark" style, labels dimmed). Contrast ratios are against `--bg` and must be rechecked during implementation.

### 2.1 Interface tokens

| Token | Hex | Use |
| --- | --- | --- |
| `--bg` | `#0F1418` | App background |
| `--surface` | `#172026` | Panels, sheets, tab bar |
| `--surface-2` | `#1F2A31` | Cards, list rows, inputs |
| `--border` | `#2C3A42` | Dividers, input borders |
| `--text` | `#E8EEF1` | Primary text (≈ 15:1) |
| `--text-muted` | `#9AABB4` | Secondary text (≈ 7.5:1) |
| `--accent` | `#3FB8AF` | Links, focus ring, primary buttons (dark text on accent) |
| `--focus` | `#7FDBFF` | 2 px focus outline with 2 px offset |
| `--danger-text` | `#FF8A8F` | Form errors |

### 2.2 Warning layer

| Status | Colour | Pin shape | Text label |
| --- | --- | --- | --- |
| Watch, severity band 1 (P90–95) | `#F2B33D` amber | Triangle | Watch · Moderate |
| Watch, severity band 2 (P95–99) | `#F07C2E` orange | Triangle | Watch · High |
| Watch, severity band 3 (≥ P99) | `#E5484D` red | Triangle | Watch · Severe |
| Watch, low evidence quality | Severity colour, **dashed 2 px white outline** | Triangle | … · Needs verification |
| No unusual decline | `#6E9BB5` slate blue (deliberately not "safe" green) | Circle | No unusual decline |
| Insufficient data | `#7C8A92` grey with diagonal hatch | Square | Insufficient data |

Severity band boundaries are **proposals** until M1B confirms them (TRD §5.3).

**Areas without verified boundaries are never shown as coloured polygons**, only as station pins. A polygon is filled only when `areas.boundary_geojson` and `boundary_source` are both set (Schema §3.3).

### 2.3 Exploitation layer (official categories)

Shown only when this layer is selected, so its colours never mix with the warning layer.

| Category (official) | Colour | Fill opacity |
| --- | --- | --- |
| Safe (< 70%) | `#2FA36B` | 0.35 |
| Semi-critical (70–90%) | `#E7C14A` | 0.35 |
| Critical (90–100%) | `#F08A35` | 0.35 |
| Over-exploited (> 100%) | `#D9443F` | 0.35 |
| Saline / not assessed | `#7C8A92` hatch | 0.25 |

The legend title includes the source and assessment year, e.g. "Groundwater exploitation · CGWB 2025 assessment". **The category labels and thresholds above are placeholders.** The legend uses the exact labels and thresholds of the verified assessment edition (`exploitation_units.category`), which may differ.

## 3. Typography

- Family: **Inter** (self-hosted, `@fontsource/inter`), falling back to `system-ui, -apple-system, Segoe UI, Roboto, sans-serif`.
- Numbers: `font-variant-numeric: tabular-nums` for depths, dates and percentages.

| Style | Size / line height | Weight | Use |
| --- | --- | --- | --- |
| Display | 24 / 32 | 600 | Area name in details |
| Title | 18 / 26 | 600 | Section headers, tab titles |
| Body | 15 / 22 | 400 | Default text |
| Body strong | 15 / 22 | 600 | Status, action |
| Small | 13 / 18 | 400 | Meta: source, dates, legend |
| Metric | 28 / 32 | 600 | Latest depth |

Minimum text size is 13 px. Sentence case throughout; no all-caps tracking labels.

## 4. Layout and spacing

- Spacing scale: 4, 8, 12, 16, 24, 32 px. Radius: 8 px for cards and inputs, 12 px for panels and sheets, full for chips.
- Elevation: one shadow for floating elements (`0 4px 16px rgba(0,0,0,.4)`); no glows.

### 4.1 Breakpoints

| Name | Width | Layout |
| --- | --- | --- |
| Phone | < 640 px | Full-screen map; bottom tab bar (56 px); search bar floating at top; details as bottom sheet (50% → 92%); legend collapsed to a button |
| Tablet | 640–1023 px | As phone, with legend expanded; sheet max-width 560 px centred |
| Desktop | ≥ 1024 px | Top bar with tabs and search; map fills the remainder; details as a 400 px right side panel; legend floating bottom-left |

### 4.2 Map screen anatomy (desktop)

*Illustrative wireframe (M1–M2, three tabs). Names, depths, scores and statuses are placeholders, not real results.*

```
┌─────────────────────────────────────────────────────────────────┐
│ HydroPulse   Map  History  Report          [Search Hyderabad…]  │
├─────────────────────────────────────────────────┬───────────────┤
│ [Map | List]  [Warning ▾ / Exploitation]        │ Station X   × │
│                                                 │ ▲ Watch · Mod.│
│           ▲   ●      ▲                          │ Measured+fcst │
│      ●        ■   ●                             │ Check recent… │
│   ▲      ●                                      │ 00.0 m · date │
│                                                 │ Outlook…      │
│ ┌ Legend ─────────┐                [⊕ Use my    │ Evidence NN/100│
│ │ ▲ Watch …        │                  location]  │ [History]     │
│ └─────────────────┘   © OSM · OpenFreeMap       │               │
└─────────────────────────────────────────────────┴───────────────┘
```

In M3 a fourth tab (Saved) and a Save button are added.

## 5. Components

| Component | Notes |
| --- | --- |
| **Tab bar** | **3 tabs in M1–M2** (Map, History, Report Card); **4 from M3** (+ Saved); icon and label; `aria-current="page"`; bottom on phones, top on desktop |
| **Search box** | Station-name matches first (works without any provider), then MapTiler place suggestions when a key is configured, restyled with tokens; "Monitored stations" and "Places" headings; clear button; `role="combobox"` |
| **Locate button** | Floating, 44 × 44 px; shows a spinner while locating |
| **Layer switch** | Segmented control: Warning / Exploitation |
| **View toggle** | Segmented control: Map / List |
| **Legend** | Floating card, collapsible; one per layer; includes shapes and line styles, not just colour swatches |
| **Station pin** | Shape by status (triangle, circle, square), 20 px visual, 44 px hit area; selected pin gets a white ring |
| **Status chip** | Shape icon + text label; colours from §2.2 |
| **Details panel (desktop)** | **Non-modal** `<aside role="complementary">` with an `aria-label`; focus moves to the heading on open but isn't trapped; the map stays operable; Esc and × close it |
| **Details sheet (phone)** | **Modal** `role="dialog"` with `aria-modal="true"`; focus is trapped while open; background inert; Esc and × close it and return focus |
| **Metric row** | Label (Small, muted) and value (Metric); date always next to the value |
| **Outlook block** | Latest depth → **day-14 endpoint** with its date and interval bar (two points, no line through the intermediate days, since the model predicts only the endpoint); or an "Outlook unavailable" note with the reason and a link to the Report Card |
| **Evidence quality meter** | "Evidence quality NN/100 · <band> (at issue)" using the stored integer: High ≥ 75, Medium 50–74, Low < 50 (e.g. 78 → High, 68 → Medium; illustrative). Shows the weakest component; missing data as a separate fact line ("6 of the 28 days to 27 Nov had no valid reading"); two meters when both triggers are active. Never worded as confidence or probability. |
| **Freshness lines** | Small text, separate lines: latest measurement (live age) · warning based on readings up to · last successful import · last refresh attempt (with status). Optional "Newer readings exist since this warning" note. |
| **Rollback / expiry banner** | Info banner "Showing an earlier publication (issued <date>)"; "Outlook expired" note in the outlook block |
| **Action card** | Title (Body strong), one-line reason, timing chip, effort chip (Low/Medium/High), source chip (official source name linked, or "General guidance"), expandable steps (`aria-expanded`). Max 3 visible + "More steps". No icons that imply guaranteed outcomes. |
| **Borewell stress chip** | "Borewell stress near this station: Elevated", with shape + text (▲ High, ◆ Elevated, ● Normal, ■ Not assessable); colours reuse the warning palette |
| **Borewell check sheet** | Form in a modal sheet (phone) or the side panel (desktop): numeric inputs with units (m, kL), `inputmode="decimal"`, list input for water-struck depths, inline validation, privacy note "Saved only on this device", and "Delete my borewell data" |
| **Borewell result** | Two-row depth diagram (illustrative): ground → station level → your estimated pumping level → water-struck depths → pump, with margins labelled in metres; probability as text ("about 30% chance by 11 Dec, based on 38 past errors"); risk band chip; caveat block always visible |
| **Water-board actions row** | Under a ranked-list row when the toggle is on: compact list of B-actions with source chips |
| **Ranked list row** | Full-row button; status chip, name, trigger, evidence band, date; keyboard focusable |
| **Map attribution** | Always visible bottom-right: "© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap", plus MapTiler attribution when its search is used; also in the About text |
| **History feed item** | Date, type icon (measurement, outlook, warning), summary; expandable with `aria-expanded` |
| **Readings table** | Real `<table>` with caption, sortable column headers (`aria-sort`), pagination |
| **Depth chart** | Recharts line of daily median depth; y-axis labelled "Depth below ground (m), deeper ↓" with deeper values plotted lower; real gaps shown as breaks (`connectNulls=false`); issued day-14 outlooks shown as separate endpoint markers with intervals; accompanied by the table |
| **Report Card rows** | Every evaluated station, including **failed** ones, with a pass/fail chip, text reason, MAE ratio and interval |
| **OTP sheet** | Phone field with fixed `+91`; 6-digit code field with `autocomplete="one-time-code"`; resend cooldown timer |
| **Banner** | Info, warning and error variants with icon and text; used for outages and coverage gaps |
| **Toast** | Bottom-centre, 5 s, with an optional Undo action; `role="status"` |
| **Empty state** | Short sentence + one action |

## 6. Accessibility

- WCAG 2.1 AA contrast for text and essential graphics; status never conveyed by colour alone (shape + text + line style).
- Every control is keyboard operable; logical tab order; visible focus (`--focus`); skip link to the list view.
- The list view is the accessible equivalent of the map. Map pins are also reachable by keyboard (Tab cycles visible pins; Enter opens details).
- Touch targets ≥ 44 × 44 px.
- Phone sheet is modal (focus trapped, background inert); desktop panel is non-modal (focus moves in, not trapped). Both return focus to the trigger on close; Esc closes both.
- Charts have a data table equivalent.
- `prefers-reduced-motion` disables sheet and fly-to animations.
- Language attribute `en-IN`; dates formatted as "27 Nov 2026"; depths as "14.9 m below ground".

## 7. Mobile and desktop experiences

| | Phone | Desktop |
| --- | --- | --- |
| Navigation | Bottom tab bar | Top bar |
| Details | Bottom sheet, draggable, half then full height | Right-hand side panel |
| Legend | Collapsed button | Expanded floating card |
| Search | Floating at top, full width | In the top bar |
| History | Chart above, feed below, table on demand | Chart and feed side by side, table below |
| List | Full-screen list | List replaces the map area; details still open on the right |

## 8. Interaction and motion

- Map `flyTo` on search or selection: 600 ms ease-out (instant with reduced motion).
- Sheet open: 200 ms slide; panel: 150 ms fade/slide.
- Hover on desktop pins shows a compact tooltip: name, status, latest depth and date.
- Loading: skeleton rows in lists and panels; no full-screen spinners after first load.
- No pulsing markers, gradients or decorative animation; motion only confirms user actions.

## 9. Copy guidelines

- Plain, calm, specific (illustrative example): "Groundwater at this station fell 1.4 m in the last 14 days, more than in 95% of the same weeks in past years."
- Never claim to predict when a society's tank or borewell runs dry. Warnings describe the aquifer near a monitoring station.
- When only one trigger is available, say which evidence is missing ("No unusual measured decline · Outlook unavailable"), never a blanket "all clear".
- Always pair a number with its date and unit.
- Say what is unknown: "Outlook unavailable", "Needs verification", "No monitoring station near here".
- Call nearby stations suggestions ("Nearby monitoring stations"), never coverage of the searched place.
- Say "evidence quality", never "confidence" or "probability".
- Never promise property-level outcomes; the explainer states that warnings describe the area around a monitoring station.
