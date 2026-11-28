# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4); dual-agent framework approved.
- **Current milestone:** **M1A authorized** (user, 2026-11-28) and in progress. Stop at the M1A gate; M1B is not authorized.
- **Setup:** WF-01…WF-06 done. WF-05 verdict was FAIL; reconciled (ImplementationPlan §2.7). Codex hasn't re-reviewed the corrections.
- **Git:** `master` (documentation) holds the commit "WF-05 reconciliation, WF-06 approval, M1A authorization" on top of `7d9d1b5`. Implementation is on `claude/implementation`; M1A-01 = `d302a22`. Implementation is not merged into `master`.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `.ai-context/*` and `docs/TRACKER.md`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** M1A-01: 69 tests pass; real run 3,743,521 rows, 929 stations, 0 rejected; independently cross-checked with a stdlib script. Artifacts: Claude worktree `ml/artifacts/identity/`.
- **Contract versions:** CT-01…CT-09 are all `draft` (TRD §15).
- **Latest integration checkpoint:** the documentation commit above, synchronized into both worktrees.
- **Blockers:** none for M1A. Later: credential rotation before M1C database access; P0-09 judging criteria unknown.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| M1A-01 | Claude | 2026-11-28 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | Committed `d302a22`; independent review pending |
| M1A-02 | Claude | 2026-11-28 | claimed | `D:\Projects\HydroPulse-Claude\ml\` | Local progression |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `reviewed` → `integrated` (AgentRules §6.2).
