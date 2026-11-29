# HydroPulse: runbook (local, credential-free)

| | |
| --- | --- |
| **Status** | Covers local collection, publication and health checks (2026-11-29). Database loading and offline export aren't covered here; **alert delivery doesn't exist** (§10). Not on `master` yet: run from the Claude worktree |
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
| Health report (§8) | `backend.ops.health` | no |
| Current areas and effective status | `backend.pipeline.run status` | no |
| Verify publication checksums | `backend.pipeline.run verify` | no |
| Make an earlier publication current | `backend.pipeline.run rollback <id> --note "reason"` | no |
| Coordinate evidence worksheet | `backend.pipeline.run coordinates` | no |
| Rainfall cell export (draft interface) | `backend.pipeline.rain_export --first-year 2021 --last-year 2025` | no |

| Command | Exit codes |
| --- | --- |
| `backend.pipeline.run` | 0 done (including "unchanged, skipped"); 1 failed; 2 usage or quality gate; 3 another run active |
| `backend.pipeline.collect` | 0 done; 1 something failed (other sources may have succeeded); 2 usage or no matching resource; 3 another collection running |
| `backend.ops.health` | 0 healthy; 4 attention needed; 5 critical; 1 the check couldn't run; 2 usage |

A publishing run takes about one minute; an unchanged one a few seconds. A weekly collection with nothing new took about 12 seconds on 2026-11-29.

Download behaviour:

- Only official HTTPS hosts, redirects included. A certificate error fails at once and is never bypassed.
- Up to `--attempts` (default 5) tries per request, 60 s socket timeout, waits of 5, 10, 20 and 40 s; a `Retry-After` in seconds is honoured, capped at 120 s. Requests start at least 1 s apart.
- A partial file (`<version>.part`) is resumed on the next attempt or run. It's discarded if the server resumes at the wrong position, if it passes the 3 GB cap, or if the publisher gives nothing to identify the version.
- A file failing its checksum or size check is renamed `*.rejected` and never enters the archive. A version already held (snapshot or original) isn't downloaded again.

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
| `ml\artifacts\logs\` | Weekly script logs: UTF-8, user profile path masked, newest 52 kept |
| `ml\artifacts\health\` | Health reports written with `--out` |

In the shared data folder:

| Path | Content |
| --- | --- |
| `snapshots\`, `rainfall\` | Immutable snapshots, each with a `.manifest.json` |
| `manifests\metadata\`, `manifests\runs\` | Saved portal metadata and weekly collection records (small files added by every collection) |
| `manifests\catalog.jsonl` | One line per archived snapshot |
| `manifests\collector\lock` | Collection lock; the file stays, the lock ends with the process |

Nothing prunes snapshots, saved metadata, `runs.jsonl`, publications or `*.rejected` files. `runs.jsonl` grows by two lines per run. Removing any of them is a manual decision; snapshots and publications are never edited.

## 5. Recovery

| Situation | What happens or what to do |
| --- | --- |
| Download fails or portal is down | Rerun later; partial files resume. Publication uses the held versions. Don't loop reruns against a failing portal |
| One weekly source fails | The others are still collected; exit 1; the reason is in `manifests\runs\` and the log |
| Disk below the 5 GB reserve, or full | The download is refused or stopped; a partial file is kept. Free space and rerun |
| `*.rejected` file | The download didn't match the publisher. The next run starts again; if it repeats, report it |
| `verify` says `manifest missing` | A write was interrupted. Rerun the collection: it rebuilds the manifest only after the checksum matches. Until then a publication run that needs the file fails |
| `verify` says `manifest unreadable`, or a snapshot checksum fails | Keep the file, don't publish from it, report it. Nothing overwrites it |
| Run fails | Current publication unchanged; read `runs.jsonl`; fix and rerun |
| Quality gate fails | Current publication unchanged; inspect `gate_results`. Don't loosen thresholds without approval |
| Process killed | The next run marks the old run `succeeded` (note "recovered after crash") if its publication was committed, else `abandoned`. Uncommitted and `.building-*` folders are never read |
| Exit 3 | Another run or collection holds the lock; wait and retry |
| Wrong or damaged current publication | Roll back (below) |
| `index.json is unreadable` | Runs stop and leave it unchanged. It's written atomically, so this means outside damage: keep a copy and report it. There's no automatic rebuild |
| `refresh_status.json is unreadable` | Move it aside and rerun; it's rebuilt, but earlier success and change times are lost |
| Damaged line in `runs.jsonl` | Skipped; published run ids aren't reused |

### Rollback (local)

1. `backend.pipeline.run verify`, and choose an earlier publication that passes.
2. `backend.pipeline.run rollback <id> --note "reason"`. Only the current pointer and that entry's note change; nothing is deleted and no publication is made. A publication failing its checksums is refused.
3. `backend.pipeline.run status`. Read-time rules show old inputs as stale. `refresh_status.json` isn't rewritten by a rollback.
4. A run with unchanged inputs keeps the rollback. A run with new inputs or configuration publishes a new current publication, so fix the cause first. `--force` never republishes an identical fingerprint. To undo a rollback, run `rollback` with the later id.

Rollback is tested on temporary stores (`backend\tests\test_ops.py`, `test_pipeline.py`); on 2026-11-29 the real store held publications 1 to 3, with 3 current.

## 6. Weekly collection (manual)

```powershell
powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1          # collect, then publish locally
powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1 -Check   # offline setup check
```

- Collects groundwater, Telangana rainfall, CWC Telangana rainfall and IMD district-wise rainfall, then publishes locally from the held verified versions. `-SkipPublish` collects only. IMD gridded files aren't part of the weekly run.
- Exit code: the publication's if it failed, otherwise the collection's, so a failed source gives 1 even when publication succeeded. If another collection is running, nothing is published (3).
- `-Check` records a dry run in `runs.jsonl`. It verifies snapshots, not publications (use `backend.pipeline.run verify` or the health report). When the held inputs are already published, the dry run ends `skipped_unchanged` after selecting and checksumming them: it does **not** repeat processing or the quality gates. `backend.pipeline.run --local-only --dry-run --force` does.
- Keep at least 5 GB free on D:. A new current-year groundwater version adds about 0.1 GB.
- Last online run (2026-11-29 05:04 IST): exit 0; all eight resources matched held versions, so no data file was downloaded; publication skipped as unchanged (still publication 1). `-Check` then exited 0.
- Last offline check (2026-11-29 08:03 IST): `-Check` exit 0; run 11, `skipped_unchanged` (publication 3). None of the 199 visible Windows scheduled tasks refers to HydroPulse.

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

## 8. Monitoring and failure reporting

Run after every collection or publication, and whenever the app looks out of date. **Nothing runs it automatically and nothing is sent**: the operator reads the output and exit code.

```powershell
ml\.venv\Scripts\python -m backend.ops.health                              # full report
ml\.venv\Scripts\python -m backend.ops.health --skip-snapshots             # no input or archive checksums
ml\.venv\Scripts\python -m backend.ops.health --out health_latest.json     # also save under ml\artifacts\health\
```

The report (`schema: health-1`) is JSON: `overall` (`ok`, `attention`, `critical`), `exit_code`, `findings` (worst first; `check`, `level`, `code`, `message`) and the facts per check. Local paths, phone numbers, URL credentials and secret-like strings are masked by pattern; read a report before sharing it. It writes nothing to the store. If a run is recorded as `running`, it takes the run lock for an instant to see whether one is active.

| Check | Critical (exit 5) | Attention (exit 4) |
| --- | --- | --- |
| `runs` | No successful run; last success over 15 days; last run failed or failed a quality gate; run recorded as running with no lock holder | Last success over 8 days; last run abandoned; newer dry run failed; unreadable log lines |
| `refresh` | | A source's last attempt unsuccessful; held version not validated or not published; publisher lists a version not held |
| `publications` | Nothing published; store missing; current publication fails checksums | Rolled back; an earlier publication fails checksums |
| `staleness` | Newest measurement over 7 days old; all published inputs stale | |
| `sources` | | Newest saved portal listing isn't in the current publication; no saved metadata |
| `collection` | | A source failed in the last weekly record; none for 8 days; none recorded |
| `disk` | Under 5 GB free (downloads are refused) | Under 10 GB free |
| `snapshots` | Archived snapshot damaged; current publication's input missing or changed; pinned file missing | |
| `retention` | | Rejected downloads held; a publication's snapshot links unreadable |

A check that can't read its input reports `check_failed` (critical) and the others still run. The 7-day measurement rule is TRD §5.3.5; **the 8-day, 15-day and 10 GB thresholds are proposals**. `sources` and `refresh` compare only with metadata already saved: they can't know about a version published since the last collection.

| Finding | Action |
| --- | --- |
| `last_run_failed`, `last_run_quality_gate_failed` | §5; the previous publication is still current |
| `run_interrupted` | Publish again; the next run resolves the old record |
| `publication_input_missing` or `_changed`, `archived_snapshot_damaged` | Keep what is there; restore the file from a backup under the same name, or collect again if the publisher still serves that version |
| `current_publication_damaged` | Roll back to a publication that verifies (§5) |
| `all_measurements_stale` | Collect. If the portal has nothing newer, Insufficient data is the correct display |
| `disk_low`, `disk_below_reserve` | Free space outside the HydroPulse folders first; removing HydroPulse files is a deliberate decision (§9) |

## 9. Retention, backup and configuration

**Retention.** The health report's `retention` check lists file counts and bytes for snapshots, rejected and partial downloads, portal metadata, collection records, publications, the run log, weekly logs and originals, and which archived snapshots the proposed policy protects. It protects publication-linked snapshots (including model training inputs); `backend.pipeline.collect retention` uses only `pins.json` and the newest four, so **don't delete anything on the strength of that command alone**. Not covered: `catalog.jsonl`, export folders, research artifacts and database rows. Nothing is deleted automatically except weekly logs beyond 52. The policy isn't approved for execution.

**Backup (manual; no automated backup exists).**

| What | Why |
| --- | --- |
| `ml\artifacts\publications\` | Issued records are history; a rerun makes new records, not the old ones |
| Shared data folder (`snapshots\`, `rainfall\`, `manifests\`) and the originals | The publisher may no longer serve an old version |
| `ml\artifacts\m1b\`, `ml\artifacts\m1b_evaluation_log.json` | Preserved experiment evidence |

Copy while no run or collection is active. After a restore, run `backend.pipeline.collect verify`, `backend.pipeline.run verify` and the health report. Publications record absolute snapshot paths, so a restore to a different folder shows those inputs as missing in the health report. A full restore hasn't been rehearsed.

**Deployment and configuration.**

| Item | Value |
| --- | --- |
| Machine | One Windows machine; the operator runs every command; no service, listening port or scheduled task |
| Python | 3.11 venv from `ml\requirements.lock.txt`; the database loader also needs `backend\requirements.txt` |
| Settings | §1 variables; the process environment overrides `ml\.env`; `HYDROPULSE_DOWNLOAD_DIR` optionally overrides the snapshot folder |
| Pipeline configuration | `backend\config\pipeline.json`; any change alters the processing fingerprint, so the next run publishes again |
| Credentials | None for anything in this runbook |
| Moving the code | Update the paths in §7; run `-Check` and the health report |

## 10. Alerts (M3): not operational

`backend\notify\` holds eligibility rules, the delivery state machine and a fake in-memory provider for tests. There is no real provider, database writer, command or setting that enables sending. Design, open decisions and activation preconditions: [M3Foundations](M3Foundations.md).
