JalDrishti: Hyperlocal Groundwater Intelligence & Water-Stress Early Warning
Proposed solution · working title · pilot city: Hyderabad · built to be extended to any hard-rock Indian city
0. The 60-second pitch
Hyderabad is a city where the same year can flood the roads and dry the borewells. Official groundwater data is monthly, station-level and locked in PDFs. Residents get none of it in a form they can act on.
JalDrishti turns scattered public data plus citizen reports into five things nobody gives a neighbourhood today:
1.  Ground Health Score: how healthy is the aquifer under my area, and is it getting better or worse?
2.  Decline Velocity: how fast is my area's water table falling, after removing the effect of rainfall? And in how many days or months will it cross my borewell depth?
3.  Borewell Failure Forecast: probability and expected time-to-failure for a borewell, with honest uncertainty.
4.  Community Water Stress: supply vs demand gap per neighbourhood, now and in future seasons.
5.  Waterlogging and Drainage Risk: where will water pool in the next 0-3 hours, and which of those spots could instead be turned into recharge points.
All of it is delivered in Telugu, Hindi, Urdu and English over WhatsApp and phone calls (Sarvam AI + Twilio), and every forecast is stored in a Prediction Ledger that is automatically scored against actual data when it arrives. We do not just predict; we keep score publicly.
1. Why this problem, why now
Signal
Evidence (2025-26 reporting and official releases)
Tanker demand explosion
HMWSSB tanker bookings reached 62,565 in October 2026, up 233% from 18,806 a year earlier (Telangana Today)
City-level collapse
Hyderabad district's average groundwater depth fell to 11.10 m bgl from 4.80 m a year earlier; Golconda recorded the worst fall (Telangana Today)
State-level whiplash
After excess rain, January 2026 showed a rise in 88% of mandals (Deccan Chronicle). By October 2026, levels had fallen in 554 of 621 mandals amid a 24% rainfall deficit (Daily Pioneer)
Supply shortfall
An HMWSSB official cited 585 MGD supplied against about 735 MGD needed for the CURE area, a 150 MGD deficit (Telangana Today)
Flood side
One joint-action-team count lists 913 waterlogging points (258 major, 290 medium, 365 minor) across the city (Siasat)
The insight that drives our design: the swing from rise (Jan 2026) to crash (Oct 2026) in under a year proves that raw water-table trends mislead. A fall during a drought is climate. A fall during a normal year is over-extraction. Nobody separates the two for residents. We do.
2. Research gaps and how we close each one
#
Gap we found
Why it matters
Our answer
G1
Resolution mismatch. Official monitoring is station-level and monthly. The GHMC-to-ORR report for July 2025 used 57 piezometers. A CGWB Medchal-Malkajgiri study shows depth ranging from 3.76 to 35.06 m bgl within one district.
Levels vary far more than stations can capture, so a neighbourhood has no data of its own
Spatial interpolation (regression kriging) with an uncertainty map, plus citizen observations as extra sensors
G2
Climate vs extraction is confounded. Raw trends swing with the monsoon.
A drought-year fall gets read as over-pumping, and vice versa
Rainfall-normalised decline velocity (Section 5.2)
G3
No borewell-level failure labels in any public dataset we found.
ML on borewell failure cannot be trained honestly
Three-source label strategy: crowd reports via WhatsApp, tanker-booking proxy, and physics-based margin as fallback
G4
Forecasts are rarely scored in public. In our search we found no Hyderabad groundwater service that publishes forecast-vs-actual scorecards.
Nobody can tell whether a forecast is any good
Prediction Ledger with automatic scoring and a public model report card
G5
Data is locked in PDFs. Monthly Ground Water Department reports, aquifer-mapping reports and yearbooks are PDF documents.
Slow, error-prone, discourages reuse
Sarvam Vision document AI to extract tables into a validated database
G6
Official numbers disagree. Outlets report different October statewide averages (7.77 vs 8.28 m bgl); waterlogging counts range from 535 to about 1,000 depending on report and date.
Silent data errors poison models
Provenance and validation layer: every number stored with source, retrieval date and file hash
G7
Flood and drought are handled in silos. Waterlogging lists are static, held by civic agencies; groundwater sits with a different department.
Rain that floods a street never recharges the aquifer
Flood-to-Recharge matching (Section 5.6)
G8
Language and access barrier. Outputs are English PDFs; the people affected are RWAs, tanker-dependent households, and non-English speakers.
Information that cannot be read is not information
Sarvam voice and text in Indian languages over WhatsApp and phone
G9
Satellite gravity data is too coarse for neighbourhoods. GRACE covers India in only 52 mascon blocks.
Cannot resolve a borewell or a colony
Use GRACE only as a regional context feature, never as a local truth
G10
Point forecasts hide risk.
People over-trust a single number
Prediction intervals, calibrated probabilities and rainfall what-if scenarios
3. System overview: five engines, one memory, two channels
 DATA SOURCES            INGESTION & MEMORY                 ENGINES                      CHANNELS
---------------        ----------------------       --------------------------      ------------------
 CGWB / India-WRIS --->                       --->  E1 Groundwater Forecast     --->  Web dashboard
 Telangana GWD PDFs -->  Sarvam Vision OCR     --->  E2 Ground Health &          --->  (map, cards,
 TSDPS / AIKosh rain ->  Validation layer      --->       Decline Velocity            ledger scorecard)
 IMD / CHIRPS / POWER ->  PostGIS + Timescale  --->  E3 Borewell Failure         
 HMWSSB tanker CSVs -->  Raw archive (hashed)  --->  E4 Community Water Stress   --->  WhatsApp (Twilio)
 DEM / LULC / geology ->  Feature store        --->  E5 Waterlogging & Drainage  --->  Voice calls (Twilio)
 Citizen reports ----->  PREDICTION LEDGER <----  scores vs actuals, drift,    --->  + Sarvam STT/TTS/
                                                  retraining triggers                 translate/LLM
Principle: engines produce numbers, the LLM only narrates them. Sarvam's language model never invents a forecast; it reads results from our API and explains them.
4. Data foundation
Need
Primary source
Notes
Groundwater level (history)
India-WRIS / CGWB; India Data Portal CSV mirrors
Manual and telemetric series; WRIS downloads are clumsy (one district at a time), so we script it
Groundwater level (local, monthly)
Telangana Ground Water Department monthly reports
PDF tables; mandal-wise depth and rainfall; extracted with Sarvam Vision
Aquifer properties
CGWB aquifer-mapping reports (Medchal-Malkajgiri, Rangareddy)
Exploratory drilling points, weathered and fractured zones, geophysics
Resource status
INGRES
Mandal-level stage of extraction and category
Rainfall (best)
TSDPS network of 1,044 automatic weather stations (hourly); daily sets on AIKosh
Raw AWS data via RTI has been quoted at a per-station fee, so use published sets
Rainfall (long history)
IMD gridded (0.25 deg, 1901 onward), CHIRPS (0.05 deg), NASA POWER, ERA5-Land
Fills gaps and gives pre-2014 context
Supply and tankers
HMWSSB tanker CSVs (OpenCity, from data.telangana.gov.in); official supply statements
We saw 2023 months; check for later files
Demand norms
CPHEEO 135 lpcd (150 for metros), with seasonal correction from the Hyderabad household study
Household-level demand deviates from the norm by season
Terrain, land cover, geology
DEM (SRTM or Cartosat), Sentinel-2 land cover, geological maps
Not verified in this research round; confirm access before building
Waterlogging points
GHMC, Cyberabad and Malkajgiri hotspot lists, graded major / medium / minor
Currently news-sourced; request official lists
Our own data
WhatsApp citizen reports, RWA survey, optional IoT sensors
The label source nobody else has
Raw archive rule: every downloaded file is stored unchanged with SHA-256 hash and retrieval date. Cleaned tables are rebuilt from the archive, never edited by hand.
5. The five engines
5.1 Engine 1: Groundwater Forecast
Target: monthly depth to water level (m bgl) per monitoring station, horizon 1-6 months.
Candidate models (all compared in backtests):
Model
Role
Seasonal-naive
The baseline every other model must beat
ETS / SARIMA
Classical seasonal benchmark
SARIMAX
Rainfall (lags 0-3 months, 3- and 6-month cumulative), temperature, and a tanker-demand extraction proxy as exogenous inputs
XGBoost on lag features
A global model pooled across stations, to help data-poor stations
Simple ensemble
Average of the top performers, weights set by backtest
LSTM is deliberately not the starting point: about 130 monthly observations per station is too little for deep learning to be defensible.
Differentiator: rainfall what-if scenarios. Instead of one forecast, we run the model under dry, normal and wet monsoon scenarios (for example the 20th, 50th and 80th percentile of historical IMD rainfall). Output is a fan: If this monsoon is dry, your area crosses 25 m by April; if normal, it recovers to 14 m by November.
Spatial step: station forecasts are interpolated to a 500 m grid by regression kriging using terrain and geology covariates. The map shows confidence, which decreases with distance from the nearest station.
5.2 Engine 2: Ground Health and Decline Velocity
This is the engine that answers is the aquifer getting sick, and how fast?
Step 1: remove the climate. Fit a rainfall-response model. The part of the water-table change that rainfall explains is climate; the residual is the human signal (extraction, recharge loss, urbanisation).
Step 2: measure velocity. On the residual, compute the Theil-Sen slope (robust to outliers) with a Mann-Kendall significance test corrected for autocorrelation. Report m/year with a confidence interval.
Step 3: detect breaks. Run change-point detection (PELT or CUSUM) to flag when a decline started accelerating, for example after a new layout or tower cluster came up.
Step 4: Days-to-Critical.
Days-to-Critical = (Depth_critical - WaterLevel_now) / DeclineVelocity_per_day
Depth_critical   = borewell pump setting or a regional safe threshold
Intervals come from bootstrapping the slope, so the output reads like about 140 days (range 90-230).
Ground Health Score (0-100), five sub-indices:
Sub-index
What it captures
Level
Current depth relative to the area's own decadal percentile
Trend
Rainfall-normalised decline velocity
Recovery
Monsoon rise per 100 mm of rain (a recharge-efficiency proxy using the water-table-fluctuation idea: recharge is roughly specific yield times rise)
Resilience
How quickly levels fall during dry spells
Stress
Stage of extraction from INGRES plus tanker-booking intensity
Weights start as expert-set (faculty input), then are stress-tested with sensitivity analysis and compared against ledger outcomes. Bands: Healthy, Watch, Stressed, Critical.
5.3 Engine 3: Borewell Failure Prediction
Failure definition (fixed up front): yield below the required threshold, or pump dry for N consecutive days, within horizon H. Without a written definition the model has nothing to predict.
Three layers, because labels are scarce:
Layer
Method
When it is used
L1 Physics margin
Margin = pump setting depth minus forecast water level, with a quantile band from Engine 1
Always; this is the explainable baseline and the cold-start fallback
L2 ML classifier
Random Forest, compared against XGBoost, with calibrated probabilities
Once we have enough real or proxy labels
L3 Survival model
Cox or Weibull model, optionally random survival forest, predicting time to failure
Where we have borewell age and failure dates
Features: L1 margin, local decline velocity, neighbouring-station levels, rainfall deficit, borewell depth and age, pumping hours, borewell density nearby, geology (weathered and fractured zone thickness, hard-rock setting), and tanker-booking intensity.
Label sources (G3):
1.  Crowd labels from WhatsApp reports and an RWA survey (real, small, high value).
2.  Proxy labels: spikes in tanker bookings for an area, joined with falling levels. This is our own modelling assumption, so it is tagged proxy and validated against crowd labels wherever both exist.
3.  Physics-simulated labels for demos only, clearly marked synthetic and never mixed into reported accuracy.
Rigour that makes it defensible:
• Spatial cross-validation (leave-one-area-out). Random splits leak neighbouring borewells and inflate accuracy.
• Calibration (isotonic or Platt) and Brier score, so 70% risk really means about 70%.
• SHAP explanations shown to users: risk is high because the area's water table fell 3 m in 4 months and your borewell is 12 years old.
• Cold start: a new borewell inherits its neighbourhood's risk through hierarchical shrinkage.
• Context: published Indian groundwater-potential studies use RF and XGBoost with well-yield data for ground-truthing, including a CSIR-NGRI Hyderabad study reporting 86% accuracy, so our choice sits on solid precedent.
5.4 Engine 4: Community Water Stress
Demand_t   = Population x lpcd_season          (lpcd from CPHEEO norm, seasonally adjusted)
Supply_t   = Piped + Tanker + Estimated groundwater yield
Deficit    = max(0, Demand - Supply)
WSI (%)    = Deficit / Demand x 100              (Demand > 0; same time window and boundary)
Supply and demand are forecast separately, so we can say whether a future shortage is a supply problem (aquifer falling) or a demand problem (population growth, summer load). Output tiers: Green, Amber, Red, Black, each mapped to an action: advisory, tanker pre-positioning, restriction, emergency.
5.5 Engine 5: Waterlogging and Drainage Risk
Two distinct phenomena, handled separately:
Type
Cause
Our signal
Pluvial (surface) waterlogging
Intense rain exceeds drain capacity; blocked or encroached nalas
Rain intensity, terrain, imperviousness, drain proximity
Groundwater-induced waterlogging
Shallow water table after heavy recharge; poor infiltration
Engine 1 water level plus soil moisture
Static layer (risk map): Topographic Wetness Index, HAND (height above nearest drainage), flow accumulation, impervious fraction, distance to nala or lake, and soil type. Scored per 100 m cell.
Dynamic layer (nowcast, 0-3 h and 24 h):
• Hourly rainfall from nearby TSDPS weather stations, 1 h / 3 h / 24 h totals, plus antecedent 5-day rain.
• A per-hotspot rain-intensity-duration threshold learned from past events and complaints: when this much falls in this long near this point, it waterlogs.
• A gradient-boosted model on top, trained with hotspot lists as positives and citizen reports as live labels.
Validation: after big storms, compare flagged zones against Sentinel-1 radar flood extent (radar sees through cloud) and citizen reports.
Why this beats the status quo: civic hotspot lists are static and graded major, medium or minor. We make them dynamic, rain-triggered and hyperlocal, and we add two-way reporting.
5.6 The bridge: Flood-to-Recharge Matching
The signature feature. For every waterlogging hotspot we ask: can this water be sent underground nearby?
RechargeSiteScore = WaterloggingRisk x RechargePotential x LandAvailability
RechargePotential = f(depth to water, weathered-zone permeability, local decline velocity)
Harvestable volume (L/season) = CatchmentArea x Rainfall x RunoffCoefficient x CaptureEfficiency
The output is a ranked list of recharge pit and percolation sites where flooding and aquifer decline overlap. One intervention, two problems. This also aligns with the state's push for rainwater-harvesting pits.
6. The Prediction Ledger: learning from the purana record and from actuals
This is the backbone of credibility.
6.1 Three-layer archive
Layer
Contents
Bronze (raw)
Original PDFs, CSVs, API dumps, unchanged, hashed
Silver (clean)
Station-month and mandal-month tables, units standardised, validated against schema and range checks
Gold (features)
Model-ready features with a data-snapshot ID so any forecast can be reproduced exactly
6.2 Ledger design
Every forecast is written before its outcome is known, as an append-only record:
Field
Meaning
forecast_id, issued_at, target_date, horizon
Identity and timing
entity_id
Station, grid cell, mandal, or borewell
model_id and version, features_hash, data_snapshot_id
Exact reproducibility
point, lo80, hi80, lo95, hi95
Forecast with intervals
p_fail (for borewell)
Calibrated probability
status
live or retrospective
Optionally each row stores the hash of the previous row, so the ledger is tamper-evident.
6.3 Closing the loop with actuals
Actual arrives from
Compared against
Monthly Ground Water Department release
Water-level forecasts
HMWSSB tanker data
Water-stress and borewell-stress forecasts
WhatsApp feedback after the window passes
Borewell failure probabilities
Post-storm citizen reports and radar
Waterlogging alerts
Scores computed automatically: MAE, RMSE, MASE (versus seasonal-naive), prediction-interval coverage, pinball loss, Brier score, calibration curve, and for waterlogging, recall and precision of alerts. Skill score shows whether we beat the baseline.
6.4 Honest labelling of history
On day one we run a rolling-origin backtest over past years, mimicking real-time use (the model only sees data up to each forecast date). Those rows are tagged retrospective. Forecasts from launch onward are tagged live. The public report card shows them separately, so retrospective results can never pass as live performance.
6.5 Drift and retraining
A drift monitor watches input distribution shift (for example PSI) and residual drift (CUSUM). If skill drops below baseline or drift crosses a threshold, the system flags the model and runs champion-challenger retraining. Models are versioned in an experiment tracker.
7. The human layer: Sarvam AI and Twilio
7.1 What each does
Component
Use in JalDrishti
Sarvam Saaras / Saarika (speech-to-text)
Understands Telugu, Hindi and code-mixed voice notes and calls
Sarvam Bulbul (text-to-speech)
Speaks alerts and answers in natural Indian-language voices
Sarvam Mayura / Translate
Translates alerts and advisories across Indian languages
Sarvam Chat model
Explains risk and answers questions, grounded on our API outputs only
Sarvam Vision (document AI)
Digitises Ground Water Department PDFs and scanned or handwritten borewell logs
Twilio WhatsApp
Two-way chat: subscriptions, alerts, reports, feedback
Twilio Voice
Phone-call alerts and IVR for people without smartphones
Twilio SMS
Fallback alerts (see compliance note)
Sarvam documents a voice-agent pattern of three steps (hear, decide, speak) and lists Twilio among its integrations, so the pairing is a supported path.
7.2 Five conversation flows
1.  Onboard: user sends Hi on WhatsApp. Language is detected, they choose a language, share a location pin, and give consent. Area is stored at grid level, not exact address.
2.  Weekly Water Health Card: area score, decline velocity, Days-to-Critical, water-stress tier, and a short voice-note version.
3.  Threshold alerts: borewell risk rising, tanker advisory, or a waterlogging warning ahead of rain. Critical alerts escalate to a voice call.
4.  Report by voice: a resident sends a Telugu voice note such as maa bore endipoyindi (our borewell has dried up). Saaras transcribes it, an extraction step produces structured JSON (event type, depth, since when, pump hours), and the record enters the label store as pending. A confirmation goes back as a voice note.
5.  Ask anything: Will my borewell last this summer? The agent calls the risk API and narrates a templated answer with the interval.
7.3 The feedback loop that powers the ledger
After a forecast window ends, the bot asks: We predicted your area would turn Red by April. Did your borewell run dry? A one-tap answer becomes a verified ground-truth label. This single loop solves label scarcity (G3) and live scoring (G4) at once.
7.4 Anti-abuse and quality
• A report becomes verified after consensus from several users in the same cluster, or after matching a station reading.
• Reporter reliability scores down-weight noisy reporters.
• The LLM is restricted to tool-retrieved numbers; if the API has no number, it says so.
7.5 Compliance notes (verify before launch)
• Twilio SMS in India: the domestic route requires DLT registration of entity, sender ID and templates. The international route avoids DLT but uses random short codes and bypasses the Do-Not-Disturb registry. Two-way SMS is not supported through standard application-to-person channels in India, so two-way flows live on WhatsApp.
• WhatsApp: business-initiated messages need pre-approved templates. For the demo we can use the WhatsApp sandbox; production needs a verified business number.
• Sarvam model names change quickly. Public sample repos still show older versions than the current docs (Saaras v3, Bulbul v3, Sarvam-105B), so pin versions and check the current model list before building.
• Privacy: phone numbers and locations are personal data under India's data-protection law. Collect explicit consent, store coarse grid location, allow deletion on request.
8. Product features by user
User
Features
Resident / RWA
Water Health Card; borewell risk with Days-to-Critical; rain what-if slider; tanker planning; waterlogging warning; voice and WhatsApp in local language; one-tap reporting
Ward officer / water board / civic agency
Heat-map of Ground Health; ranked vulnerable colonies; predicted tanker demand by zone; dynamic waterlogging nowcast; recharge-site recommendations; downloadable reports
Faculty / researcher
Open model report card; reproducible data snapshots; ledger exports; backtest notebooks; documented methods for the paper
Dashboard pages: City map (health, risk, stress layers) · Area detail (history, forecast fan, scenario slider) · Borewell lab (risk, SHAP drivers) · Waterlogging live map · Recharge opportunities · Model Report Card (forecast vs actual, skill vs baseline, coverage).
9. Tech stack
Layer
Choice
Ingestion
Python scripts, Prefect or cron; Sarvam Vision for PDFs
Storage
PostgreSQL with PostGIS and TimescaleDB; Parquet files for bronze and silver
Validation
pandera or Great Expectations schema checks
Modelling
statsmodels, pmdarima, scikit-learn, XGBoost, lifelines (survival), MAPIE (conformal intervals), SHAP
Geospatial
GeoPandas, rasterio, PyKrige, whitebox or pysheds for TWI and HAND
Tracking and monitoring
MLflow; Evidently for drift
API
FastAPI
Frontend
Next.js or React with MapLibre and Recharts
Messaging and voice
Twilio (WhatsApp, Voice, SMS); Sarvam API (STT, TTS, translate, chat, vision)
Deployment
Docker; any container host
Uncertainty method note: SARIMAX gives native intervals; for tree models we use conformal prediction, which gives valid coverage without distribution assumptions.
10. Evaluation plan
Engine
Metrics
Pass condition
E1 Forecast
MASE, RMSE, interval coverage, rolling-origin
MASE below 1 against seasonal-naive; 80% interval covers about 80%
E2 Decline velocity
Sensitivity of slope to rainfall model; synthetic-injection tests
Recovers a planted decline rate within tolerance
E3 Borewell
PR-AUC, Brier, calibration, C-index; leave-one-area-out
Beats the physics-margin baseline out of area
E4 Water stress
Error against tanker and supply records
Tier agreement with observed tanker intensity
E5 Waterlogging
Recall (missing a flood is costly) and precision, lead time
High recall on historical hotspots; alerts issued before reports
Ledger
Skill vs baseline over time, drift flags
Public report card updates automatically
Ablations we will show: with vs without rainfall input; local vs pooled models; with vs without citizen labels. Showing what each part adds is what makes the work credible.
11. Build plan with an honest cut line
Priority
Scope
Must (core demo)
Data pipeline with raw archive; Engine 1 (baseline, SARIMAX) with scenarios; Engine 2 velocity and Days-to-Critical; Engine 3 L1 physics margin; Engine 4 water balance; WhatsApp onboarding plus one alert and one voice-report flow; ledger with retrospective backtest; report card page
Should
Engine 3 L2 classifier on crowd and proxy labels; Engine 5 static risk map plus rain-threshold nowcast; Sarvam Vision PDF extraction; voice-call alert
Stretch
Survival model; Sentinel-1 validation; Flood-to-Recharge ranking; IoT sensor on a few wells; DLT-registered SMS
Order of work: data and ledger first (everything depends on them), then engines, then channels.
12. Risks, ethics and limits
Risk
Mitigation
Few real borewell labels
Honest three-source strategy; synthetic data never counted in accuracy
LLM making up numbers
LLM can only narrate tool outputs; refuses when the API has none
Alert fatigue or false alarms
Calibrated probabilities, tiered thresholds, per-user alert caps
Over-trust in forecasts
Always show intervals; disclaimer that this complements, not replaces, a hydrogeological survey
Data conflicts between sources
Provenance on every record; conflicts flagged, not silently resolved
Privacy
Consent, coarse locations, deletion on request
Vendor change (model versions, WhatsApp or DLT rules)
Pinned versions; thin adapter layer so services can be swapped
Stale pilot data
Ledger drift monitor triggers retraining
13. What makes JalDrishti stand out
#
Differentiator
Why judges will care
1
Rainfall-normalised decline velocity
Separates drought from over-extraction, which news-level analysis cannot do
2
Days-to-Critical with intervals
A number people can act on, with honest uncertainty
3
Prediction Ledger and public report card
We publish our own scorecard; most projects only show a single accuracy figure
4
WhatsApp feedback loop that turns users into ground-truth sensors
Solves the label gap nobody else addresses
5
Sarvam-powered multilingual voice (Telugu, Hindi, code-mixed)
Reaches people English dashboards never will
6
Sarvam Vision for PDF digitisation
Unlocks official data that is otherwise unusable at scale
7
Rain what-if scenarios
Planning tool, not just a forecast
8
Flood-to-Recharge matching
Connects flooding and aquifer depletion into one intervention
9
Spatial cross-validation and calibration
Technical rigour that survives expert questioning
10
Uncertainty map
We show where we do not know, which builds trust
Five-minute demo story
1.  Show the paradox: January 2026 rise vs October 2026 crash, one chart.
2.  Open an area: Ground Health Score, decline velocity, Days-to-Critical fan.
3.  Drag the rain scenario slider: dry vs normal monsoon changes the fan live.
4.  Send a Telugu voice note on WhatsApp reporting a dry borewell; watch it become a structured record and a voice reply.
5.  Show a waterlogging alert before rain peaks, and the recharge-site recommendation for the same spot.
6.  End on the Model Report Card: forecast vs actual, skill over baseline.
Appendix A: Key formulas
WSI (%)            = max(0, Demand - Supply) / Demand x 100
Days-to-Critical   = (Depth_critical - WL_now) / v          v = rainfall-normalised decline rate
Recovery index     = (Post-monsoon rise in m) / (Monsoon rainfall in 100 mm)
Recharge (WTF idea)= SpecificYield x WaterTableRise
MASE               = MAE_model / MAE_seasonal_naive
Brier              = mean( (p_fail - outcome)^2 )
Appendix B: Sources used in this research round
Telangana Ground Water Department monthly reports (including GHMC-to-ORR, July 2025) · CGWB aquifer-mapping and yearbook reports · INGRES · India-WRIS and India Data Portal · TSDPS and AIKosh weather datasets · IMD gridded data, CHIRPS, NASA POWER, ERA5-Land · HMWSSB tanker data on OpenCity · CPHEEO and MoHUA norms · Hyderabad household water-consumption study (2025) · Sarvam AI documentation · Twilio India SMS guidelines · Telangana Today, Deccan Chronicle, Siasat, Daily Pioneer reporting (2025-26).
Next step for the team: confirm the pilot neighbourhood cluster, then lock the Must list in Section 11.