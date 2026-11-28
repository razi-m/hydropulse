---
name: context-bridge
description: Explicitly prepare, hand off, or resume local software development between Codex CLI and Claude Code in the same repository, using shared on-disk context and Git verification. Activate only when the user requests context-bridge or a development handoff.
---

# Context Bridge

This skill works in either Codex CLI or Claude Code. The user chooses one mode: **prepare**, **handoff**, or **resume**. If no mode is specified, ask for the mode; do not guess and do not automatically switch agents.

Read `AGENTS.md`, then the applicable documents in `.ai-context/`. Respect existing project instructions and their precedence. The repository source code, working tree, and test output are authoritative over handoff claims.

## General safety

- Work in the current repository only. Never assume the other agent's chat transcript, private reasoning, or session state is accessible.
- Never automatically commit, push, merge, reset, clean, stash, checkout, install dependencies, or delete files.
- Never overwrite user changes or existing project rules. Do not edit `AGENTS.md` or `CLAUDE.md` as part of a handoff.
- Do not record secrets, credential values, personal information, or full `.env` contents in context files.
- Do not fabricate commands, outcomes, files, or decisions. Label unchecked items as `not verified`.
- When observing Git state, inspect `git status --short --branch` and relevant `git diff` / `git diff --cached`, without printing secret values into the handoff. Inspect untracked filenames separately; diffs do not include untracked content.
- Don't run expensive tests unless explicitly requested or reasonably needed for a handoff and feasible; distinguish previous test results from ones verified now.
- Keep `.ai-context/` compact and actionable; don't copy entire chat logs or source files.

## Mode: prepare (read-only)

1. Read `.ai-context/PROJECT.md`, `STATE.md`, `DECISIONS.md`, and `HANDOFF.md` if present.
2. Inspect current Git branch/status and the code/files relevant to the outstanding task. Determine whether context is current or stale; if there is no handoff, reconstruct only what the code supports.
3. Do not modify any source files or shared context files, and do not start coding.
4. Report: project objective, latest known task, what is complete, what remains, risks/discrepancies, and whether ready to resume. Ask only if a blocking ambiguity exists.

## Mode: handoff (context-only writes)

1. Review current task, recent work visible to this agent, Git status and diffs, relevant files, and available test results. Note new/untracked files explicitly.
2. Update `.ai-context/STATE.md`: latest objective, completed/in-progress/next work, blockers, evidence and commands run, and current branch.
3. Update `.ai-context/HANDOFF.md` with timestamp if available, outgoing agent, current branch, Git changes summary (including untracked files), relevant paths, exact next step, validation commands and outcomes, risks, and open questions. Mark uncertain details clearly.
4. Update `.ai-context/DECISIONS.md` only for important confirmed new decisions and their reasons; do not invent them. Update `PROJECT.md` only if the user explicitly requests changing stable project facts.
5. No application code changes, Git commits, Git pushes, or test-install side effects in this mode. End with a concise handoff summary and stop.

## Mode: resume

1. Read the shared context files, project instructions and relevant source code. Inspect current Git branch/status, including unstaged/staged changes and untracked files.
2. Reconcile handoff claims against the working tree. Check whether a newer change or another agent has invalidated the handoff. If so, report the conflict and avoid destructive actions.
3. State in 3-6 sentences the objective, last completed state, exact next action, and known uncertainties.
4. Continue the explicitly unfinished work only if the next action is unambiguous and safe under existing instructions. Otherwise ask one focused question before making edits.
5. As meaningful milestones complete, keep `.ai-context/STATE.md` concise and updated, especially before the session ends. Do not automatically create another formal handoff unless requested.

## Context quality checklist

A useful handoff should tell the next agent: what to build, what is already working, which files changed, why key choices were made, which tests actually ran, what's broken, and the very next action. Prefer evidence and file paths over lengthy prose. Stop if source conflicts cannot be reconciled safely.
