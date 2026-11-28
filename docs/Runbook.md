# HydroPulse: runbook (local, credential-free)

| | |
| --- | --- |
| **Status** | Covers the local pipeline only (2026-11-29). Database publishing, offline export and alerts aren't implemented. Not on `master` yet: run from the Claude worktree |
| **Run from** | `D:\Projects\HydroPulse-Claude`, PowerShell |
| **Python** | `ml\.venv\Scripts\python.exe` (3.11.9; `ml\requirements.lock.txt`) |

## 1. Settings

Non-secret paths in the ignored `ml\.env`:

| Variable | Meaning |
| --- | --- |
| `HYDROPULSE_RAW_DIR` | Original CSVs, read-only |
| `HYDROPULSE_DATA_DIR` | Shared data folder (`D:\Projects\HydroPulse-Data`) |

Pipeline settings: `backend\config\pipeline.json`. Station notes: `ml\station_notes.json`. No credential is needed or read.

## 2. Commands

| Purpose | Command (prefix `ml\.venv\Scripts\python -m`) | Network |
| --- | --- | --- |
| Current portal metadata | `backend.pipeline.collect metadata groundwater` | yes |
| Collect all weekly sources | `backend.pipeline.collect weekly` | yes |
| Verify archived snapshots | `backend.pipeline.collect verify` | no |
| Retention report (never deletes) | `backend.pipeline.collect retention` | no |
| Check a publication without publishing | `backend.pipeline.run --local-only --dry-run` | no |
| Publish locally | `backend.pipeline.run --local-only` | no |
| Current areas and effective status | `backend.pipeline.run status` | no |
| Verify publication checksums | `backend.pipeline.run verify` | no |
| Make an earlier publication current | `backend.pipeline.run rollback <id> --note "reason"` | no |
| Coordinate evidence worksheet | `backend.pipeline.run coordinates` | no |
| Rainfall cell export (draft interface) | `backend.pipeline.rain_export --first-year 2021 --last-year 2025` | no |

Exit codes of the pipeline: 0 done (including "unchanged, skipped"); 1 failed; 2 usage or quality gate; 3 another run active. A run takes about one minute.

## 3. First run from nothing

1. Create the environment: `py -3.11 -m venv ml\.venv`, then `ml\.venv\Scripts\python -m pip install -r ml\requirements.lock.txt`.
2. Set the two variables.
3. `backend.pipeline.collect metadata groundwater` (needed once; selects which held files are current).
4. `backend.pipeline.collect fetch groundwater` (downloads only versions not already held).
5. `ml\.venv\Scripts\python -m hydropulse_ml.local_run` and `-m hydropulse_ml.m1b_run` from `ml\` are needed only for ML artifacts. Without `ml\artifacts\m1b\report.json` the publication has no model evaluation. **Don't rerun M1B in the preserved worktree**: it appends to the evaluation log.
6. `backend.pipeline.run --local-only --trigger initial`.

## 4. Outputs (all ignored by Git)

| Path | Content |
| --- | --- |
| `ml\artifacts\publications\index.json` | Committed publications and the current one |
| `ml\artifacts\publications\publications\<n>_run<r>\` | `manifest.json`, `tables\`, `SHA256SUMS` |
| `ml\artifacts\publications\runs.jsonl` | Run records with counts, gate results and sanitized errors |
| `ml\artifacts\publications\refresh_status.json` | Freshness facts per source |
| `ml\artifacts\exports\rainfall\<name>\` | Cells, daily values, metadata, checksums |
| `ml\artifacts\logs\` | Weekly script logs |

## 5. Recovery

| Situation | What happens or what to do |
| --- | --- |
| Download fails or portal is down | Rerun; partial files resume. Publication uses the held versions |
| Run fails | Current publication unchanged; read `runs.jsonl`; fix and rerun |
| Quality gate fails | Current publication unchanged; inspect `gate_results`. Don't loosen thresholds without approval |
| Process killed | Next run marks the old run `recovered` or `abandoned`; leftover `.building-*` folders are never read |
| Exit 3 | Another run holds the lock; wait and retry |
| Wrong publication current | `rollback`; read-time rules show old inputs as stale |
| Checksum failure on a snapshot or publication | Keep the file, don't publish or roll back to it, report it |

## 6. Weekly collection (manual)

```powershell
powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1          # collect, then publish locally
powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1 -Check   # offline setup check
```

Keep at least 5 GB free on D:. A new current-year groundwater version adds about 0.1 GB.

## 7. Scheduling: prepared, **not activated**

Needs the user's authorization (R-8). On 2026-11-29 the task objects below were built in memory to check the syntax; nothing was registered.

```powershell
$action   = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File "D:\Projects\HydroPulse-Claude\backend\scripts\run_weekly_collect.ps1"' -WorkingDirectory 'D:\Projects\HydroPulse-Claude'
$trigger  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 6:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3) -RunOnlyIfNetworkAvailable
Register-ScheduledTask -TaskName 'HydroPulse weekly collection' -Action $action -Trigger $trigger -Settings $settings   # the only step that activates it
```

| Check after registering | `Get-ScheduledTaskInfo -TaskName 'HydroPulse weekly collection'`; run once with `Start-ScheduledTask`; read the newest log |
| --- | --- |
| Remove | `Unregister-ScheduledTask -TaskName 'HydroPulse weekly collection'` |

- The machine's time zone is India Standard Time, so 06:00 is IST.
- The default registration runs only while the user is signed in; running when signed out needs a stored password and is a separate decision.
- The path points at the Claude worktree; change it when the code moves to `master`.
