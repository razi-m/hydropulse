# Station coordinate verification: pilot stations

| | |
| --- | --- |
| **Status** | Research and proposals only. **No station status has been changed.** Statuses below await user approval |
| **Scope** | 146 pilot stations (Hyderabad 40, Ranga Reddy 60, Medchal 46), including 26 that share 13 positions |
| **Access date** | 2026-11-28 UTC (29 November IST) |
| **Per-station results** | `ml/artifacts/coordinates/verification.csv` (Claude worktree); reading-level link in `series_link.csv` |

## 1. Result

| | Confirmed | Plausible | Conflict | Unverified |
| --- | --- | --- | --- | --- |
| Current | 0 | 0 | 26 | 120 |
| **Proposed** | **0** | **100** | **26** | **20** |
| Hyderabad | 0 | 15 | 13 | 12 |
| Ranga Reddy | 0 | 46 | 13 | 1 |
| Medchal | 0 | 39 | 0 | 7 |

- **No independent coordinate source was found.** Nothing can be confirmed.
- All 146 stations now have a distinct station code from India-WRIS (133 `TSGWDNHP…`, 13 `TSGWD_…`).
- The coordinates of most Hyderabad-district series in one code block are inconsistent with their own district label.

## 2. Sources checked

| Source | Access | What it gave | Licence or terms |
| --- | --- | --- | --- |
| [India-WRIS public API](https://indiawris.gov.in/swagger-ui/index.html), `Dataset/Ground Water Level` | Open, no key | Station code, name, district, coordinates, readings; agencies Telangana GW and CGWB. For Telangana GW pilot stations: well depth for 46; block, village and well type for 13 (`TSGWD_…`) | No licence statement seen in the API specification |
| [NWDP six-hourly telemetry](https://nwdp.nwic.gov.in/dataset/ground-water-level-telemetry-daily-telangana-gw) (our source) | Open | No station code, mandal or village | "Other (Open)" |
| NWDP Telangana GW manual quarterly (1991–2020, 2021–2025) | Open | Register codes `TSGWD_…` with coordinates, mandal, some villages; no site names | "Other (Open)" |
| NWDP Telangana manual monthly (2007–2026) | Open | Well ID, block, village, coordinates, well type, depth. **Contains mis-joined records** (§5) | "Other (Open)" |
| NWDP Telangana GW hourly (1991–2020) | Open | 16 stations, one in the pilot districts | "Other (Open)" |
| NWDP CGWB manual quarterly and water quality (Telangana) | Open | Downloaded; CGWB's own network, not used to identify Telangana GW series | "Other (Open)" |
| [NWDP district boundary](https://nwdp.nwic.gov.in/dataset/district-boundary) (attribute source: Survey of India) | Open, 38.6 MB | District polygons with LGD codes 507, 518, 700 | "Other (Open)"; no licence text or URL. **User must accept** |
| [NWDP village boundary, Telangana](https://nwdp.nwic.gov.in/dataset/village-boundary) | Open, 6.1 MB | Mandal at a point (context only; uses an older mandal structure) | "Other (Open)" |
| `gwd.telangana.gov.in` | **Unreachable**: connection timeout (ports 443, 80) and, from a second client, connection refused | Search results list GWD bulletins with piezometer tables; their content is unchecked | Unknown |
| `cgwb.gov.in` | **HTTP 403** to a header request; not retried | Nothing | Unknown |
| `data.telangana.gov.in` | Page shell loads (script application) | Not explored further | Unknown |
| Neer Vazhvu | Not checked | — | — |

Downloads and API responses, with URL, time and SHA-256, are in `D:\Projects\HydroPulse-Data\research\coordinates\` (`download_log.jsonl`, `wris\wris_log.jsonl`; about 190 MB including extracted boundaries). TLS verification was on; no login, CAPTCHA or block was bypassed.

## 3. Method

1. **Code match:** station name and district against India-WRIS (agency Telangana GW). All 146 matched a distinct code; repeated names were separated by position.
2. **Series link:** India-WRIS readings against the NWDP series at the same timestamp (six one-day windows, 2021–2026), tolerance 0.0051 m. Linked if at least 3 readings agree and at least half of the common ones. 1,082 of 1,161 agree; **0 of 172** agree against the position-sharing twin. 140 stations linked; 6 had too few agreeing readings.
3. **Distance:** India-WRIS against NWDP source coordinates: at most 7.7 m (India-WRIS gives four decimals).
4. **District test:** point in the stated district's polygon (stricter than the bounding box in TRD §5.1).
5. **Proposed status:** shared position → `conflict`; otherwise linked and inside → `plausible`; otherwise `unverified`.

No locality centroid, map search or satellite view was used.

**Context for the 13 `TSGWD_…` stations:** the village polygon at each position is in, or plausibly corresponds to, the stated mandal (older mandal structure); six village names match closely (for example Keshampet, Shabad, Aloor). This supports `plausible` but isn't ownership evidence.

### Independence

| Evidence | Independent? |
| --- | --- |
| India-WRIS coordinates and codes | **No.** Same agency feed and, to rounding, the same coordinates; both portals are NWIC services. It reproduces the district-inconsistent positions of §4 |
| NWDP manual quarterly position (29 of the 100 plausible have one within 100 m) | **No.** Same publisher; older register, no site names |
| Reading agreement | Identifies the series and its code; says nothing about location |
| Survey of India district polygon | **Yes**, but only for containment, not ownership |
| CGWB stations | Independent agency, different wells. Nearest: `CGWHYD0002` 84 m from Uppal Ghmc, `CGWHYD0005` 112 m from Saroornagar_1. Not the same series, so no confirmation |

**Reading of "India-WRIS metadata" (M1C §2.1 rank 2, TRD §5.1).** India-WRIS identifies the same series explicitly, so a literal reading would allow `confirmed` for the 100 stations. **Not recommended:** it is a copy of the publisher's station record, not a second observation. The user decides.

## 4. The 26 shared-position stations

"Readings" = agreeing India-WRIS readings for the station's own series; every twin comparison had 0 agreements. "Manual file" = wells in the monthly file within 100 m (unreliable, §5). All 26 stay **`conflict`**.

| Position | Station (district), code `TSGWDNHP…` | Readings | Inside own district | Manual file |
| --- | --- | --- | --- | --- |
| 17.2923, 78.4170 | Ameerpet_1 (HYD) 0170 | 8/8 | No, in Ranga Reddy (4.3 km) | "Mailardevpally" 20220752 |
| | Gaganpahad (RR) 0554 | 4/8 | Yes | |
| 17.3000, 78.4256 | Musheerabad Mandal (HYD) 0172 | 8/8 | No, in Ranga Reddy (3.2 km) | none |
| | Rajendranagar_2 (RR) 0555 | 7/7 | Yes | |
| 17.3086, 78.4407 | Aliyabad_1 (HYD) 0166 | 8/8 | No, in Ranga Reddy (1.4 km) | none |
| | Mailardevpally (RR) 0550 | 8/8 | Yes | |
| 17.3133, 78.4338 | Ali Café (HYD) 0169 | 4/4 | No, in Ranga Reddy (1.8 km) | none |
| | Kattedan, Rajendranagar (RR) 0552 | 4/4 | Yes | |
| 17.3149, 78.4457 | Bahadurpura_1 (HYD) 0165 | 5/5 | No, in Ranga Reddy (0.8 km) | "Mailardevpally" 20220751, "Gaganpahad" 20220753 |
| | Mailardevpally (RR) 0549 | 8/8 | Yes | |
| 17.3257, 78.3803 | Langer House_1 (HYD) 0167 | 8/12 | No, in Ranga Reddy (4.8 km) | none |
| | Himayath Sagar (RR) 0551 | 8/8 | Yes | |
| 17.3288, 78.4277 | Bagh Amberpet (HYD) 0164 | 8/8 | No, in Ranga Reddy (1.1 km) | none |
| | Shivrampally (RR) 0548 | 4/4 | Yes | |
| 17.3556, 78.5661 | Tirumalgiri_1 (HYD) 0173 | 6/8 | No, in Ranga Reddy (3.5 km) | "Kharmanghat" 20220756 |
| | Mansoorabad_1 (RR) 0557 | 4/8 | Yes | |
| 17.3724, 78.4322 | Shalivahana Nagar (HYD) 0163 | 4/4 | Yes (0.4 km from edge) | "KPHB" 20220763, "Attapur" 20220770 |
| | Attapur_3 (RR) 0547 | 4/4 | No, in Hyderabad (0.4 km) | |
| 17.4409, 78.3870 | Kishanbag And Pooranapool 2 (HYD) 0159 | 8/8 | No, in Ranga Reddy (1.2 km) | none |
| | Madhapur_1 (RR) 0543 | 8/8 | Yes | |
| 17.4635, 78.3531 | Barkas_1 (HYD) 0153 | 8/8 | No, in Ranga Reddy (4.4 km) | "Hayathnagar" 20220759 |
| | Kondapur_2 (RR) 0540 | 8/8 | Yes | |
| 17.4801, 78.3210 | Boiguda (HYD) 0151 | 8/8 | No, in Ranga Reddy (8.2 km) | "Autonagar" 20220760 |
| | Serilingampally_2 (RR) 0014 | 15/15 | Yes | |
| 17.4869, 78.3566 | Vinayaknagar (HYD) 0150 | 8/8 | No, in Medchal (5.3 km) | "Bhupesh Guptha Nagar, Jillalguda" 20220761 |
| | Hafeezpet_1 (RR) 0539 | 7/7 | No, in Medchal (0.3 km) | |

### Findings

- **They are 26 distinct series with distinct codes.** The two series at a position never agree in the sampled readings, and both portals give both the same position. Either two instruments are co-located (not shown by anything found) or at least one position per pair is wrong.
- **Hyderabad side:** 12 of 13 lie outside Hyderabad district.
- **The wider pattern:** of 22 Hyderabad stations with codes `0150`–`0173`, **21 lie outside the district**, up to 8.8 km. All 18 other Hyderabad pilot stations (codes `0129`–`0149`) lie inside. This points to a block-level error in the publisher's station list (coordinates or district), which is an inference, not an established cause.
- **Ranga Reddy side:** 11 of 13 are inside their district. That doesn't show the position is theirs, so they stay `conflict`.

## 5. Confidence limits

- `plausible` means only: unshared, inside the stated district, and consistent across two services of the same publisher. A wrong position inside the right district would pass.
- **The manual monthly file is not usable as evidence.** Several IDs in the 1047–1060, 1641–1649, 1731 and 3041–3042 ranges, labelled Bhupalpally, Sangareddy or Sircilla, carry Hyderabad positions, while the quarterly register places the same IDs in their own districts (checked for 1047, 1049, 1060, 1641, 1649 and 3041). In the 2022 block, several wells fall outside their stated mandal (for example, 20220746–750, labelled Serilingampally mandal, fall in the Hayathnagar and Saroornagar areas).
- For 35 of the 100 plausible stations, including Bachupally, that file puts another district's well within 100 m. This is recorded in the station note, not used to downgrade.
- **Reading mismatches:** 79 of 1,161 differ, in the 2025-05-01 and 2026-02-10 windows. Some NWDP values are `1.0` where India-WRIS has a depth (Gaganpahad). The cause is unknown; it is a data-quality question separate from location.
- Boundary accuracy and survey date are unstated. No station lies within 100 m of its district edge.
- The 100 m tolerance is still a **proposal**.

### Unverified (20)

| Reason | Stations |
| --- | --- |
| Outside stated district (15) | Hyderabad: Bowenpally_2, Chilkalguda, Gaganmahal, Golconda Mandal, Gudimalkapur_1, Kummariwadi, Panjesha 1&2, Tarnaka_1, Uppuguda. Medchal: Bollaram/ Alwal (in Sangareddy, 17.8 km), Hasmathpet_1, Kothapet_2, Mahendrahills, Singapur Township. Ranga Reddy: Miyapur_1 |
| Series link not established (5 more; Kummariwadi also fails this) | Indira Park, Nimh Hasmathpet, Vengal Rao Park, Nacharam_2, Velugu Gutta-14 |

The five unlinked stations are inside their districts; more reading windows would probably settle them.

### Bachupally

Code `TSGWDNHP0055`, 7.3 m from the NWDP position, 12/12 readings agree, inside Medchal (1.0 km from the edge). Proposed **`plausible`**, not confirmed. India-WRIS states a well depth of **100 m** (unverified): relevant to the publisher question about the plateau near 74.55 m, but it doesn't explain it.

## 6. Decisions needed from the user

1. Approve 0 confirmed, 100 plausible, 26 conflict, 20 unverified (or keep all unverified until the publisher replies).
2. Accept or reject the district boundary file and its "Other (Open)" label.
3. Confirm that India-WRIS alone does **not** meet `confirmed`, and approve rewording TRD §5.1 and M1C §2.1.
4. Approve or change the 100 m tolerance.

## 7. Next steps

1. **Send the publisher e-mail** ([DataPublisherQuestions](DataPublisherQuestions.md)), adding:
   - the `TSGWDNHP…` code beside each station in question 5, and a request for the surveyed coordinates, datum, mandal, village and well depth per code;
   - whether coordinates or district labels of codes `TSGWDNHP0150`–`0173` are wrong (21 of 22 Hyderabad stations fall outside Hyderabad);
   - the 15 outside-district stations in §5;
   - the mis-joined records in the manual monthly file.
2. Retry `gwd.telangana.gov.in` from another network, or ask the department for the piezometer list (also CGWB Southern Region, Hyderabad, if the Board holds the installation list).
3. After approval, apply statuses through the pipeline (not done here) with provenance "Location as reported by the source".
4. Optionally add reading windows for the five unlinked stations.

## 8. Reproduction

Scripts in `ml/artifacts/coordinates/`: `fetch_sources.py` and `fetch_wris.py` (downloads), then `series_link.py` (opens the raw CSVs read-only), then `build_verification.py` (uses `geo.py`). Standard library only.
