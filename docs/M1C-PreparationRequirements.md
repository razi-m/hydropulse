# HydroPulse: M1C preparation requirements (coordinates, downloads, credentials)

| | |
| --- | --- |
| **Status** | Requirements prepared under G6. **Download and snapshot parts authorized and implemented locally 2026-11-29** ([M1BR-ProgressReport §I](M1BR-ProgressReport.md)): shared folder `D:\Projects\HydroPulse-Data` outside both worktrees (P-1), network downloads from official sources (P-2), retention reported only (P-3). Not committed. **No database access** |
| **Related** | ImplementationPlan M1C-00, M1C-01, M1C-02, S-00; TRD §4, §5.1; Schema §3.1 |

## 1. Hard condition

**No live database access until the credentials have been rotated** (user, 2026-11-29). This replaces the 2026-11-28 rotation waiver.

| Step | Who | Done when |
| --- | --- | --- |
| Rotate the Supabase database password and secret key | User | New values saved by the user in the ignored `backend/.env`; never pasted in chat |
| Rotate any other credential that was shared in chat (for example Twilio or map keys) before it is used | User | Same |
| Update the pooler connection string, which reuses the database password | User | Same |
| Confirm old values are rejected and the new login works | User confirms; first login under M1C-01 authorization | Recorded in the tracker without values |
| Place credentials per worktree only when the task needs them | User | Agents never copy or print them |

## 2. Coordinate verification (D5)

None may be mapped. Status in the local publication of 2026-11-29 (146 pilot areas): 26 `conflict` (13 shared positions), 120 `unverified`, 0 `plausible` or `confirmed`. Per-station worksheet: `python -m backend.pipeline.run coordinates`. Publisher questions: [DataPublisherQuestions](DataPublisherQuestions.md).

### 2.1 Acceptable evidence

| Rank | Source | Counts as confirmation? |
| --- | --- | --- |
| 1 | Written station list or metadata from the Telangana Ground Water Department (the publisher) | Yes |
| 2 | CGWB / India-WRIS station metadata that identifies the same series | Yes, if the link to this series is explicit |
| 3 | Neer Vazhvu provenance naming its official source | Only if that source is obtained and cited |
| — | Inside district boundary and unshared coordinates | No: `plausible` only |
| — | Map search, satellite view, matching locality name | **Never** |

Availability of sources 1 and 2 hasn't been established.

### 2.2 Record per station

Station ID and source key · source coordinates · evidence source, link or document name, access date · identifier in that source · its coordinates and the distance between them · district · resulting status (`confirmed`, `plausible`, `conflict`, `unverified`) · note · user approval.

### 2.3 Proposed rules

- Distance tolerance for agreement: **100 m** (proposal); larger differences stay unresolved.
- Shared coordinates at 4 decimals stay `conflict` until ownership is evidenced.
- Corrected display coordinates never change the station ID.
- `plausible` needs a district boundary file with recorded source and licence; none is available yet.
- Mapping follows TRD §5.1: only `plausible` and `confirmed`, with provenance shown.
- **First stations:** Bachupally, then any station proposed for publication.

### 2.4 Needed from the user

Request the station list from the publisher, or name another source you accept.

## 3. Download folder (M1C-00)

### 3.1 Proposal

| Item | Requirement |
| --- | --- |
| Variable | `HYDROPULSE_DOWNLOAD_DIR` in the ignored `ml/.env` |
| Location | `D:\Projects\HydroPulse-Claude\ml\data\downloads\` (TRD proposed default) |
| Separation | Must not equal, contain or lie inside `HYDROPULSE_RAW_DIR`; the program refuses to start otherwise |
| Originals | Read-only, never moved, renamed, overwritten or deleted |
| Layout | `<resource_id>/<YYYYMMDD>_<md5>.csv`; date = UTC download date |
| Writing | `.part` file, retry and range resume, MD5 checked against portal metadata, then atomic rename |
| Existing file | Same MD5 → reuse; different MD5 → fail and keep the file |
| Manifest | Per snapshot: resource ID, URL, portal MD5, size, last-modified, download time, verification result |
| Retention | Keep everything until M2 sign-off; then newest 4 per resource plus any linked to a publication, model or evaluation |
| Git | Stays ignored (`ml/data/*`); verify with `git check-ignore` before first download |
| Disk | About 0.5 GB per full pair today (409 MB + 95 MB); 26 GB free on D:. Weekly copies of the current-period file add about 5 GB a year and growing. Stop with a clear error below 5 GB free (proposal) |
| Backup | The folder lives inside a worktree; removing the worktree would delete the archive. Back it up, or choose a path outside both worktrees |
| Scheduled runs | From Claude's worktree until M2 sign-off; revisit before enabling Task Scheduler |
| Rainfall | If approved, same rules in a separate subfolder per resource |
| Tests | Raw-folder write guard; overlap refusal; partial-download recovery; checksum mismatch |

### 3.2 Decisions needed

| ID | Question | Recommendation |
| --- | --- | --- |
| P-1 | Inside the worktree, or outside both (for example `D:\Projects\HydroPulse-Data\downloads\`)? | **Outside**: survives worktree removal. This differs from the TRD default |
| P-2 | Authorize network downloads from NWDP | Needed before any fetch |
| P-3 | Retention as above | Approve |
