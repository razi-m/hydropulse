# Project

- **Name:** HydroPulse (Datanyx '26, Problem Statement #1705, UrbanTech).
- **Objective:** station-backed groundwater early warning for Hyderabad. It includes a 14-day XGBoost outlook, measured and forecast Watch warnings with evidence quality, borewell stress and a Borewell check, and a cited Action Planner for residents and the water board.
- **Approved plan:** `docs/` revision 4 (approved 2026-11-28) with amendments 4.1. Scope and milestones are in `docs/PRD.md` and `docs/ImplementationPlan.md`.
- **Stack:**
  - Python pipeline (pandas, XGBoost) in `ml/` and `backend/`;
  - Supabase Postgres + Auth (migrations in `db/`);
  - React + Vite + TypeScript, MapLibre + OpenFreeMap, MapTiler geocoding in `frontend/`;
  - Twilio Verify and the WhatsApp sandbox (M3).
- **Architecture:**
  - A weekly Python job fetches the official NWDP telemetry, validates it, models, and publishes to Supabase in one transaction.
  - The browser reads public views with the publishable key.
  - There is no separate application server.
- **Agents and ownership** (operating policy: `AGENTS.md`; rules: `docs/AgentRules.md` §6):
  - **Claude Code:** ML, data, backend (`ml/`, `backend/`), and the initial integration coordinator.
  - **Codex:** frontend and database (`frontend/`, `db/`).
  - **User:** final authority on scope, architecture, contracts, gates, commits, merges and external services.
- **Integration workspace:** the original repository folder on `master`. It holds the authoritative `.ai-context/` and `docs/TRACKER.md`. Agents code in separate worktrees once they are set up (see ImplementationPlan §2.5).
- **Important commands:** not yet established (no code); see `docs/AgentRules.md` §5 for the planned commands.
