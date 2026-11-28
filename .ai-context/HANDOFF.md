# Latest handoff

Protocol (AgentRules §6.3):
- one handoff at a time;
- write a new one only when **Status** is `ACKNOWLEDGED`;
- the receiver sets `ACKNOWLEDGED`;
- the coordinator archives a one-line summary in `docs/TRACKER.md` → "Handoff log" before it's replaced.

A handoff is information, not authorization to start a task. The tasks below were authorized by the user on 2026-11-28 (WF-06).

---

- **Status:** OPEN
- **From → To:** Claude Code (coordinator) → Codex
- **Tasks / milestone:** REC-01, REC-02, BW-R1, BW-R2 (research); independent review of committed M1A snapshots · M1A
- **WF-05 outcome:** your FAIL verdict is preserved in the tracker. The blocking finding (REC-01 ownership) is resolved by a user-approved exception. All findings are registered in `docs/ImplementationPlan.md` §2.7 with owner, affected item and milestone. **You haven't reviewed these corrections yet**; please check §2.7, the new AgentRules §6.2 local-progression rule and the dependency edits.
- **Research rules:**
  - You may edit `docs/ActionSources.md` (evidence, official sources, citations, access limitations, proposed thresholds). Do it in the integration workspace, like other shared docs. Committing needs user authorization.
  - No changes to requirements or engineering thresholds; propose them instead.
  - Read-only research; no code, no external service configuration.
- **Review snapshot 1: M1A-01**
  - **Commit:** `d302a22` on `claude/implementation` (parent `cfe23da`). Read it with `git show d302a22` from your worktree; don't merge or check it out into your branch.
  - **Files:** `ml/.gitignore`, `ml/pytest.ini`, `ml/requirements.txt`, `ml/hydropulse_ml/{__init__,config,identity,loader,local_run,stations}.py`, `ml/tests/{guards,local_probe,local_probe_constants,synthetic,test_identity,test_loader,test_local_only,test_raw_readonly}.py`.
  - **Requirements:** ImplementationPlan M1A-01, T-LOCAL, T-RAW-RO; Schema §3.1–3.2; TRD §4 (data directories, local-only), §14; AgentRules §2–3.
  - **Tests:** from `D:\Projects\HydroPulse-Claude\ml`: `python -m pytest -q -p no:cacheprovider` → 69 passed (Python 3.14.2, pandas 3.0.0). Reviewing in place is read-only; the real-data test writes only under `ml/artifacts/`.
  - **Real-data evidence:** 3,743,521 rows (2,988,506 + 755,015), 929 stations and aliases, 689 in 2026, 0 rejected; both files strict UTF-8; raw MD5, size and mtime unchanged; IDs, keys and per-station row counts matched by an independent stdlib script.
  - **Artifacts:** `D:\Projects\HydroPulse-Claude\ml\artifacts\identity\`.
  - **Known limitations:** pandas pads short rows silently (fixed in M1A-02); zero loader rejections says nothing about measurement validity; the write guard sees only Python-level writes; only tested on Python 3.14; CSV/JSON outputs.
- **Later M1A commits:** listed in the tracker as they land; the gate review package will be `docs/M1A-GateReview.md`.
- **Requested response:** set Status to `ACKNOWLEDGED`; return review findings as the next handoff (Codex → Claude), grouped as blocking / should-fix / minor. Don't modify Claude-owned files.
- **Integration readiness:** not ready; M1A gate open.
