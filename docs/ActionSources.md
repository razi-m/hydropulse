# HydroPulse: Action Planner sources (REC-01, REC-02)

| | |
| --- | --- |
| **Status** | Research pass 1, 2026-11-28. Read-only web research. **Partial:** primary documents on cgwb.gov.in, mausam.imd.gov.in and indiacode.nic.in couldn't be opened from this environment (TLS errors or fetch-policy blocks). |
| **Used by** | `backend/config/action_catalog.v1.json` (M2-11a), [TRD §5.8](TRD.md) |

## Verification levels

Each catalog action cites sources at one of three levels. The UI shows the level.

| Level | Meaning | UI |
| --- | --- | --- |
| `primary` | Read in the official document itself (Act, rules, gazette, CGWB or IMD publication) | Source chip with the document name |
| `reported` | Read in a dated news report of an official announcement or order | "Reported by <outlet>, <date>" |
| `unverified` | Not confirmed in any readable source | "General guidance"; **no numeric parameter shown** |

## Findings

### S1. HMWSSB Green Water Tankers (treated wastewater for non-drinking use) · `reported`

- **What:** HMWSSB launched a Green Water Tanker programme supplying treated sewage water from STPs for **non-potable** uses: construction, landscaping, gardening, park upkeep. Launched at its 37th Foundation Day, **1 November 2026**.
- **Tankers:** 10,000 / 20,000 / 30,000 litres, branded "Green Water" and marked as **not fit for drinking**. The first phase has 21 tankers. **Priority** goes to GHMC, other municipal corporations, HMDA, government offices, parks and medians, with expansion to all divisions planned. A further expansion plan was reported on 16 Nov 2026.
- **Construction sites** must source recycled treated wastewater through designated HMWSSB green water tankers (Telangana Today, 31 Oct 2026).
- **Use in catalog:** A04 ("Shift non-drinking uses to supplied or recycled water"). The wording must say "**check availability with HMWSSB**", since societies aren't the first priority group.
- **Sources:**
  - [Siasat: HMWSSB launches Green Water Tankers](https://www.siasat.com/hmwssb-launches-green-water-tankers-for-construction-gardening-3568173/)
  - [Telangana Today: Green water service](https://telanganatoday.com/green-water-service-hmwssb-to-supply-treated-sewage-water-for-non-drinking-purposes)
  - [Telangana Today: expansion plan](https://telanganatoday.com/hyderabad-to-get-more-green-water-tankers-as-hmwssb-plans-expansion)
  - [ThePrint](https://theprint.in/india/hmwssb-starts-green-water-tanker-supply-from-stps-on-foundation-day/3087765/)

### S2. Rainwater-harvesting structures mandatory for larger premises · `reported`

- **What:** HMWS&SB (MD K Ashok Reddy) said RWH pits are mandatory for premises **over 300 square yards** (the article's standfirst says "in 300 square yards", the body says "over"). A 90-day action plan covered houses of 200 sq yd and residences over 300 sq yd within ORR limits (Telangana Today, **16 July 2025**).
- **Also reported, not read in full:**
  - a 2016 GHMC practice of refusing building permission and occupancy certificates without a marked or constructed pit;
  - a claim that Telangana Groundwater Rules 2023 require RWH for buildings over 200 m² built-up area (commentary site);
  - double tanker charges for premises without pits (Deccan Chronicle headline);
  - about 33% compliance among 23,239 buildings that required structures, 2020–25 (New Indian Express).
- **Sources disagree on the threshold.** The catalog therefore says "HMWSSB has made RWH pits mandatory for larger premises (reported: over 300 sq yd, July 2025)", and never states a legal threshold as fact.
- **Use in catalog:** A06 (rooftop harvesting) and B03 (compliance drive).
- **Sources:**
  - [Telangana Today, 16 Jul 2025](https://telanganatoday.com/rwh-pits-mandatory-for-property-in-300-square-yards-says-hmwssb)
  - [Deccan Chronicle](https://deccanchronicle.com/southern-states/telangana/rainwater-harvesting-pits-must-hmwssb-1850350)
  - [The Hans India, 2016](https://thehansindia.com/posts/index/Telangana/2016-11-02/RWH-pits-must-for-buildings-in-Hyderabad/262050)
  - [MyGate RWA guide (commentary)](https://mygate.com/blog/hyderabad-repository/rainwater-harvesting-in-hyderabad-what-every-rwa-needs-to-know-straight-from-telangana-ghmc/)

### S3. Borewell permission under the Water, Land and Trees Act (WALTA) · `reported` (Act text unread)

- **Reported (Telangana Today, 31 Oct 2026):**
  - "Prior permission from the Mandal Revenue Officer is mandatory for anyone intending to sink a borewell".
  - A site must be at least **250 m** from any public or neighbouring drinking-water source.
  - A field team and hydrogeologist inspect, then the designated officer issues **WALTA drilling permission**.
  - **New borewells are permitted only for essential drinking-water needs, with blanket bans in place.**
- **Act:** the Water, Land and Trees Act 2002 (Act 10 of 2002) was adapted to Telangana after 2014. Search summaries mention Section 8 (regulation of groundwater) and Section 14 (rig registration). **Section text not read.**
- **Use in catalog:** A10 ("Before deepening or drilling a new borewell, get a hydrogeological survey and check permission rules"). This now cites the MRO permission requirement and current restrictions as reported.
- **Sources:**
  - [Telangana Today, 31 Oct 2026](https://telanganatoday.com/hyderabad-permission-from-mro-mandatory-for-borewells-near-public-drinking-water-sources)
  - [India Code: Act 10 of 2002](https://www.indiacode.nic.in/handle/123456789/8587?locale=en) (not readable here)

### S4. CGWB Manual on Artificial Recharge of Ground Water (2007) · `unverified` (exists; text unread)

- **Confirmed:** the publication exists (CGWB, 2007; preface September 2007). It covers planning, recharge techniques and structure design, monitoring, economics, and operation and maintenance.
- **Not read:** the manual itself (TLS failure on cgwb.gov.in). So **rooftop runoff coefficients**, recharge-pit and shaft design, filter and first-flush requirements, and maintenance guidance are **unverified**.
- **Secondary:** search summaries attribute to CGWB recharge guidance the rule that **the upper 3 m of the unsaturated zone is not considered for recharge** (risk of waterlogging and salinity), and that the post-monsoon depth to water marks the minimum vadose thickness. This matches the A07 exclusion (no recharge pit where the water table is < 3 m), but is **not confirmed in primary text**.
- **Use in catalog:** A06, A07, A08 stay "General guidance" with no numbers until the manual is read. The A07 thresholds stay proposals.
- **Sources:**
  - [CGWB publication page](https://www.cgwb.gov.in/cgwbpnm/publication-detail/330)
  - [Old-site PDF](https://www.cgwb.gov.in/old_website/documents/Manual%20on%20Artificial%20Recharge%20of%20Ground%20Water.pdf) (not readable here)

### S5. CGWB Master Plan for Artificial Recharge to Groundwater in India (2020) · `unverified` (secondary only)

- **Secondary summaries say:**
  - issued April 2021;
  - recharge areas identified using **post-monsoon 2018** water levels and long-term trends;
  - national calculations target saturating aquifers to **3–5 m bgl**.
- **Not read:** the primary text.
- **Use:** background for A07 and B03 only.
- **Sources:**
  - [Vikaspedia summary](https://vikaspedia.in/energy/database/master-plan-for-artificial-recharge-to-groundwater-in-india)
  - [CGWB document](https://cgwb.gov.in/cgwbpnm/public/uploads/documents/168613326251844776file.pdf) (not readable here)

### S6. Staggered pumping · `unverified`

- No official CGWB or Telangana advisory on intermittent or staggered pumping for borewells was found.
- A 2026 EGU abstract on granitic hard-rock aquifers in peninsular India says static water levels and standard drawdown equations give poor insight into fracture-limited supply. That supports the hard-rock caveat (TRD §5.7.2), but it's research, not guidance.
- **Use in catalog:** A02 shows "General guidance". The brief itself names staggered pumping as a recommended step, and the catalog says so.
- **Sources:**
  - [EGU26-21112](https://meetingorganizer.copernicus.org/EGU26/EGU26-21112.html)
  - Organizer brief ([reference image](reference/problem-statement-1705.jpg))

### S7. Hyderabad normal rainfall (REC-02) · `unverified`

| Figure | Source | Problem |
| --- | --- | --- |
| Jun–Sep monsoon normal **745.1 mm** (2026 season: 488.3 mm, −34%) | [Telangana Today, Nov 2026](https://telanganatoday.com/hyderabad-records-34-per-cent-rainfall-deficit-as-monsoon-disappoints) | Seasonal, not annual; IMD table not read |
| Annual ~**801 mm** (1990–2020) | [weather-and-climate.com](https://weather-and-climate.com/average-monthly-precipitation-Rainfall,Hyderabad,India) | Third party; station not named |
| Annual normal **82 cm** | [Telangana Today, 2020](https://telanganatoday.com/rainfall-in-hyderabad-still-normal) | Older normal period |
| Annual **756 mm** | [Deccan Chronicle](https://www.deccanchronicle.com/southern-states/telangana/2025-may-turn-out-to-be-wettest-year-for-hyderabad-1905959) | Period and station unstated |

The official IMD files ([Telangana rainfall normals](https://mausam.imd.gov.in/hyderabad/mcdata/tsrfnormals.pdf); IMD *Climatological Tables 1991–2020*) were blocked here. **Decision:** the A06 harvesting volume stays hidden (formula and inputs only) until an IMD figure is read, per FR24.

### Runoff and collection coefficients · `unverified`

These come from the CGWB manual (S4), which wasn't read. Not shown.

## How to complete the primary verification

Download these in a browser and save them to `docs/reference/sources/` (create the folder). The agent can then read the PDFs locally and move S3, S4, S5 and S7 to `primary`:

1. CGWB *Manual on Artificial Recharge of Ground Water* (2007), [publication page](https://www.cgwb.gov.in/cgwbpnm/publication-detail/330)
2. IMD Telangana rainfall normals, [tsrfnormals.pdf](https://mausam.imd.gov.in/hyderabad/mcdata/tsrfnormals.pdf)
3. Water, Land and Trees Act 2002, [India Code](https://www.indiacode.nic.in/handle/123456789/8587?locale=en)
4. *Optional:* CGWB Master Plan 2020, [PDF](https://cgwb.gov.in/cgwbpnm/public/uploads/documents/168613326251844776file.pdf)

This doesn't block M1A, M1B or M1C. It only affects which actions in M2-11a show `primary` sources and whether A06 shows a volume.

## REC-02 source update (2026-11-29)

The India Meteorological Department's Hyderabad centre publishes [district monthly rainfall normals](https://mausam.imd.gov.in/hyderabad/mcdata/tsrfnormals.pdf). The 12 Hyderabad district values (code 448) sum to 838.6 mm. This is a derived district total from rounded month values. The retrieved table does not establish the reference period or a dataset reuse licence. Retain those limitations and keep the value out of the site calculator until IMD confirms the reference period and applicable geography.

CGWB's [2007 artificial-recharge manual listing](https://cgwb.gov.in/cgwbpnm/publication-detail/362) identifies an official rooftop-harvesting chapter. The PDF download still returned HTTP 502 in this check. The [CGWB Delhi worked example](https://cgwb.gov.in/cgwbpnm/public/uploads/documents/168613799816608756file.pdf) uses 0.8 for its stated alluvial setting. That example does not establish the runoff or collection-efficiency coefficients for Hyderabad. Cite or link the publications. Reuse terms for the underlying tables were not verified. No calculator coefficients or regulations changed.
