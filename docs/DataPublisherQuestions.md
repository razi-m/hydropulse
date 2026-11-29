# Publisher clarification e-mail (final draft, not sent)

| | |
| --- | --- |
| **Status** | Ready for the user to review, sign and send (R-9, 2026-11-29). **Nothing has been sent** |
| **To** | `hp.gwd-ts@gov.in` |
| **Recipient verification** | Author and maintainer e-mail in the official National Water Data Portal metadata for dataset `ground-water-level-telemetry-daily-telangana-gw`, in the copies retrieved 2026-11-28 (UTC). It identifies the dataset contact; delivery hasn't been tested |
| **Not verified** | Search results also show `director.tgsgwd@gmail.com`, an office at Khairtabad, Hyderabad 500004, and phone 040-23314979, from an older report. Check `gwd.telangana.gov.in` before using |
| **Before sending** | Fill the signature. Optionally attach the pilot station worksheet (`ml/artifacts/coordinates/pilot_coordinate_worksheet.csv` in the Claude worktree; public source fields only) |

## E-mail

**To:** hp.gwd-ts@gov.in
**Subject:** Clarification request: six-hourly telemetry groundwater level data, Telangana (2021–2026)

Dear Sir or Madam,

I am working on a student project on groundwater monitoring around Hyderabad. It uses the "Ground Water Level (Telemetry – Six Hourly), Telangana GW" dataset published on the National Water Data Portal. Before showing any station on a map or interpreting its readings, I would be grateful for your clarification on the points below.

**A. Station "Bachupally" (Medchal; source coordinates 17.5432, 78.3802)**

1. After the monsoon in 2023, 2024 and 2025 the reading stayed between about 74.53 and 74.63 m below ground for many weeks (on 78 to 103 days a year, spread over about 13 to 16 weeks). It still varied by a few millimetres from day to day. Is this the real water level?
2. Could about 74.5 m be a limit of the sensor or the installation (measuring range, installation depth, cable length, casing, overflow or outlet)? What are the sensor's measuring range and installation depth?
3. Shorter excursions towards about 69 m occurred in October–November 2024. Were they real, or caused by maintenance or a fault?

**B. Station identifiers and locations**

4. The files contain no station code. Is there a permanent official station identifier? Could you share the station list with identifiers, names, coordinates, mandal and village?
5. In the pilot districts, the pairs below are published with identical coordinates (to four decimal places) although they are separate data series. Which coordinates belong to which station, and what are the correct ones?

| Latitude, longitude | Hyderabad series | Ranga Reddy series |
| --- | --- | --- |
| 17.2923, 78.4170 | Ameerpet_1 | Gaganpahad |
| 17.3000, 78.4256 | Musheerabad Mandal | Rajendranagar_2 |
| 17.3086, 78.4407 | Aliyabad_1 | Mailardevpally |
| 17.3133, 78.4338 | Ali Café (the name's last letter is unreadable in the file) | Kattedan, Rajendranagar |
| 17.3149, 78.4457 | Bahadurpura_1 | Mailardevpally |
| 17.3257, 78.3803 | Langer House_1 | Himayath Sagar |
| 17.3288, 78.4277 | Bagh Amberpet | Shivrampally |
| 17.3556, 78.5661 | Tirumalgiri_1 | Mansoorabad_1 |
| 17.3724, 78.4322 | Shalivahana Nagar | Attapur_3 |
| 17.4409, 78.3870 | Kishanbag And Pooranapool 2 | Madhapur_1 |
| 17.4635, 78.3531 | Barkas_1 | Kondapur_2 |
| 17.4801, 78.3210 | Boiguda | Serilingampally_2 |
| 17.4869, 78.3566 | Vinayaknagar | Hafeezpet_1 |

6. How accurate are the published coordinates, how were they surveyed, and in which datum are they?

6a. The India-WRIS service lists station codes (`TSGWDNHP…`, `TSGWD_…`) with the same positions. Of the 22 Hyderabad-district stations with codes `TSGWDNHP0150`–`TSGWDNHP0173`, 21 fall outside the district boundary published on the National Water Data Portal (by up to about 8.8 km). Are their coordinates or their district labels wrong?
6b. In the "manual monthly" groundwater file on the portal, several well IDs (for example 1047, 1049, 1060, 1641, 1649 and 3041) carry Hyderabad positions although they are listed under other districts in the quarterly register. Could you check these records?

**C. Measurements and timestamps**

7. What is the measurement unit's reference point (ground level or top of casing), and does a negative value always mean depth below it?
8. What are the sensors' measurement precision and resolution, and how are they calibrated?
9. Which time zone are the timestamps in? Is each value an instantaneous reading or an average, and does the time mark the start or end of an interval? In 2021–2022 many readings fall at 03, 09, 15 and 21 hours, and later ones at 00, 06, 12 and 18. What changed?
10. What do positive values mean (many are exactly +1.000, others between +25 and +35)? What do very large values such as 2,800,000 indicate?

10a. At Pirjadiguda (Medipally) many recent readings are exactly +1.000. What do they indicate? At Kapra_1, several midnight readings rise sharply and fall back the same day. Is there a known sensor or logging cause?

**D. Maintenance, pumping and wells**

11. Is there a record of sensor maintenance, replacement, recalibration, relocation or outages, including June–July 2024 and June–July 2025, when many stations reported no data?
12. Are past values ever revised, and are earlier published versions of the files available?
13. For each station, could you share the well type, drilled depth, casing, screened or water-bearing zones and geology?
14. Is any monitoring well also pumped? Is information available on pumping or groundwater extraction at or near the stations, including Bachupally?

**E. Use of the data**

15. The portal lists the licence as "Other (Open)". May the data and charts derived from it be shown publicly with attribution, and how should the source be cited?
16. For the 2025 groundwater resource assessment: what reuse terms apply to the mandal categories and extraction percentages, and where can the percentages for all mandals and matching mandal boundaries be obtained?

Any partial answer would be useful. Thank you for publishing the data and for your time.

With regards,
[Your name]
[Institution]
[Contact details]
