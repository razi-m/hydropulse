# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4); dual-agent framework approved.
- **Current milestone:** **M1A ready for gate review** (2026-11-29); work stopped at the gate. M1B is not authorized.
- **Setup:** WF-01…WF-06 done. WF-05 verdict was FAIL; reconciled (ImplementationPlan §2.7). Codex hasn't re-reviewed the corrections.
- **Git:** `master` (documentation) holds the commit "WF-05 reconciliation, WF-06 approval, M1A authorization" on top of `7d9d1b5`. Implementation is on `claude/implementation`; M1A-01 `d302a22`, M1A-02 `05fd552`, M1A-03 `87513e8`, M1A-04 `b9845c3` (review snapshot). Implementation is not merged into `master`.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `.ai-context/*` and `docs/TRACKER.md`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** 121 tests pass, including the full real-data run; report and decisions D1–D8 in `docs/M1A-GateReview.md`.
- **Contract versions:** CT-01…CT-09 are all `draft` (TRD §15).
- **Latest integration checkpoint:** the documentation commit above, synchronized into both worktrees.
- **Blockers:** M1A gate needs Codex's review and the user's decisions D1–D8. Later: credential rotation before M1C database access; P0-09 judging criteria unknown.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| M1A-01 | Claude | 2026-11-28 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | Commit `d302a22` (loader later changed in `05fd552`); review pending |
| M1A-02 | Claude | 2026-11-28 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `05fd552`; review pending |
| M1A-03, T-DATA | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `87513e8`; review pending |
| M1A-04, T-LOCAL, T-RAW-RO | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `b9845c3`; review pending |
| M1A-05 | Claude | 2026-11-29 | implemented-local | `docs/` | Recommendations; user approval pending |
| REC-01 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| REC-02 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R1 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R2 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `reviewed` → `integrated` (AgentRules §6.2).
