# Current state

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). **Phase 0 approved (revision 4, 2026-11-28).** Ready to start M1A when the user says "start".
- **Git branch:** `master`, no commits yet (verified 2026-11-28). Everything is untracked. Baseline commit G-01 needs user authorization.
- **Last verified progress:**
  - Both NWDP groundwater CSVs downloaded to `ml/data/raw/`; MD5s match the portal.
  - Pilot-district audit done with throwaway scripts (to be reproduced in M1A-04).
  - Supabase Session pooler reachable over IPv4 (TCP only; login not tested).
  - Docs revised twice after external audits.
- **In progress:** nothing. Waiting for the user's "start".
- **Next action:** on "start": M1A-01 (loader + canonical identity in `ml/`, local-only, no Supabase or network).
- **Blockers:**
  - S-00 waived by the user (risk accepted).
  - P0-09: organizer judging and submission criteria unknown.
  - None for M1A. Optional: primary PDFs for citations (docs/ActionSources.md).
- **Verification / tests:** documentation-only; no code or tests exist yet.
