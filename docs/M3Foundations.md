# M3 foundations and CT-09 producer proposal

| | |
| --- | --- |
| **Status** | **Proposal** (Claude, 2026-11-29). CT-09 is `draft`: not agreed by Codex, not approved by the user. M3 is not gated or authorized for delivery (D-11, D-13) |
| **Implemented** | Pure logic in `backend\notify\`, vectors in `backend\config\ct09_vectors.proposal-1.json`, tests in `backend\tests\test_notify.py` (Claude worktree, uncommitted) |
| **Not implemented** | Real provider, database writer, migrations, Auth or Admin API calls, deletion processing, scheduling. No message can be sent and no credential is read |
| **Sources** | TRD §5.3.5, §5.6, §9, §10, §15; Schema §3.16, §3.19, §4, §5; PRD F9, F10, F17, FR15, FR16, FR23 |

Marks: **[existing]** is already in an approved document; **[proposed]** needs agreement (and approval where it changes requirements or the schema).

## 1. Ownership

| Part | Producer |
| --- | --- |
| Tables, policies, grants, view, RPCs, isolation tests (M3-01, M3-06, T-AUTH-2a) | Codex |
| Candidate selection, delivery writes, retries, deletion processing (M3-04a, M3-05, T-AUTH-2b) | Claude |
| Sign-in, saved areas, consent and status UI (M3-02, M3-04b) | Codex |

## 2. Account, session and consent

- **[existing]** Phone OTP only (`+91`), Supabase Auth with Twilio Verify. The phone stays in `auth.users`; public pages need no sign-in.
- **[existing]** `profiles` is created by a trigger on sign-up.
- **[proposed]** Defaults: `whatsapp_opt_in = false`, consent fields null.
- **[proposed]** The browser's identity is the Auth session only (`auth.uid()`); it never sends a `user_id`. On sign-out or an expired session the adapter drops all private state. The adapter needs a way to restore a session after reload (`current(): Promise<PrivateAccount | null>`), which `PersonalizationService` doesn't have yet.
- **[proposed, changes Schema §5]** Consent is written only through `set_whatsapp_consent(p_opt_in boolean, p_consent_version text)`, `security definer`, own row only, instead of a client `UPDATE` grant on `consent_*`: a client must not choose `consent_at`. Enabling requires the currently published version and sets `consent_at = now()`. Disabling sets `whatsapp_opt_in = false`, records the time and keeps the old version for history.
- **[proposed, new table]** `consent_events` (`user_id` FK cascade, `kind`, `granted`, `version`, `at`), written by the RPCs, append-only, no client write. Without it a withdrawal overwrites the evidence of what was consented to.
- **[proposed]** The adapter's `changeAlertConsent(enabled)` needs the consent text and version shown to the user; the wording isn't written.

**Withdrawal.** **[proposed]** Effective for every send decided after it commits: eligibility is read again immediately before each send, and a failed delivery isn't retried. A message the provider already accepted can't be recalled. A `pending` row is left to its normal outcome.

**Borewell data.** **[existing]** Storage and label use need separate consent; labels count only with `label_consent`. **[proposed]** Withdrawing storage consent deletes the profile and its events after confirmation; withdrawing label consent sets `label_consent = false` and excludes the event from later training (it can't be removed from an already trained model). The pipeline doesn't write these tables. `episodeCount` is the number of the profile's events with type `dry` or `low_yield`.

## 3. Saved areas

**[existing]** `saved_areas` (`user_id` default `auth.uid()`, `area_id`, `created_at`), primary key on both, at most 50 (proposal in Schema), own-row select, insert and delete. **[proposed]** FK to `auth.users` with cascade; saving twice is a no-op; no insert after a deletion request.

## 4. Deletion request

- **[existing]** `request_account_deletion()` sets `deletion_requested_at`; the pipeline deletes the user with the Admin API on its next run; cascades remove the rows.
- **[proposed]** The RPC takes no argument, acts on `auth.uid()` only, is idempotent (returns the first request time), and in the same transaction sets `whatsapp_opt_in = false`. Alerts stop at once; the UI shows "Deletion requested". No in-app cancellation.
- **[proposed]** Cascade from `auth.users` must cover `profiles`, `saved_areas`, `alert_deliveries`, delivery events, consent events, `borewell_profiles` and, through it, `borewell_events`. Schema §3.16 doesn't state the FK for `alert_deliveries.user_id`.
- **Gaps:** runs are manual (D-13), so "next run" has no time limit (CT09-07). The Admin API needs the secret key, which the least-privilege writer (D-06) must not hold (CT09-08). Backups and the provider's own logs aren't reached by the cascade; the privacy text must say so.

## 5. `alert_deliveries` and the view

| Column | Type and rule | Client |
| --- | --- | --- |
| `id` | bigint identity | read own |
| `user_id` | uuid, FK `auth.users` on delete cascade **[proposed FK]** | read own |
| `warning_id` | bigint, FK `issued_warnings` | read own |
| `channel` | `'whatsapp'` | read own |
| `status` | `pending`, `sent`, `failed`, `unknown` | read own |
| `updated_at` | timestamptz | read own |
| `attempts` | smallint 1 to 3: sends started **[proposed meaning]** | none |
| `provider_message_id` | text; required when `sent` | none |
| `error_code` | text from the closed list; required when `failed` | none |
| `created_at` | timestamptz | none |
| `run_id`, `consent_version`, `verification_id` | **[proposed]** what authorized the send | none |

Unique (`user_id`, `warning_id`, `channel`) **[existing]**. Grants and the `alert_owner_select` policy as in Schema §3.16 **[existing]**.

`v_my_alert_status` (`security_invoker`) **[proposed columns]**: `id`, `warning_id`, `area_id`, `area_name`, `channel`, `status`, `updated_at`, `measured_at`, `issued_at`. Only granted delivery columns plus public `issued_warnings` and `areas`; join through `issued_warnings.station_id = areas.station_id`. Newest first. No client insert, update or delete.

**State machine** (TRD §5.6; implemented in `ledger.py`):

| From | To | When |
| --- | --- | --- |
| none | `pending` | Row inserted before the send; an existing row means no send |
| `pending` | `sent` | Provider accepted and returned an id |
| `pending` | `failed` | Definite non-acceptance with a code |
| `pending` | `unknown` | Older than 30 minutes at the next run **[existing]**; or an exception, timeout or unclear reply **[proposed: immediately]** |
| `failed` | `pending` | Retryable code, fewer than 3 attempts, a later run, and still eligible |

- `sent` and `unknown` are final; `unknown` is never resent (FR16). Repeating the same transition changes nothing.
- **[proposed]** Retryable: `provider_unavailable_not_accepted`, `rate_limited`. Permanent: `invalid_destination`, `recipient_not_joined`, `rejected_by_provider`, `no_destination`. Unlisted codes aren't retried. The mapping from real provider errors is **unverified** and needs the provider's documentation.
- `sent` means accepted by the provider, not delivered. Delivery callbacks are out of scope.
- A crash after acceptance but before the record leaves `pending`, then `unknown`: at most one message, possibly with an unknown record.

**Delivery audit [proposed, new table]** `alert_delivery_events`: `delivery_id` (cascade), `from_status`, `to_status`, `attempts`, `reason_code`, `run_id`, `at`. Pipeline only, append-only, no phone number or message text. The run summary holds counts and reason codes only.

**Writer needs** (to add to the D-06 matrix when M3 is authorized): select and insert and update on `alert_deliveries`, insert on its events, select on the eligibility facts, and a narrow `security definer` function returning a destination only for a `pending` delivery it names. No direct read of `auth.users`.

## 6. Eligibility

All must hold; any missing or odd value refuses (`eligibility.py`; vectors in the config file).

| Rule | Refusal code |
| --- | --- |
| Publication is `normal`, current and the newest normal one (never a rollback) | `publication_not_normal`, `publication_rolled_back_or_superseded` |
| Created or crash-recovered in this run (waived only for a retry) | `publication_not_created_in_this_run` |
| `watch`, with severity 1 to 3 and a trigger, and `is_new_watch` | `not_watch`, `watch_incomplete`, `not_new_watch` |
| Station and issued input at most 7 days old, not in the future | `station_stale`, `input_stale`, `input_in_future` |
| Forecast-based trigger only with an active outlook | `outlook_not_active` |
| **D-09:** an explicit verification record that passed, matches warning, station and input time, uses an accepted criteria version and is dated | `preliminary_unverified`, `verification_*` |
| Area saved; opted in with the current consent version; no deletion request; verified phone | `area_not_saved`, `not_opted_in`, `consent_*`, `deletion_requested`, `phone_not_verified` |
| No existing row, or a retryable one | `already_recorded` |

**No Watch is eligible today.** No verification record exists or is produced, and the default policy accepts no criteria and no consent version. The ten preliminary Watches therefore can't alert anyone, under any configuration shipped here.

**Severity changes** follow `is_new_watch`: true on entering Watch or on a higher band; false when equal or lower. Known consequences for CT09-03:

- A Watch that passes through Insufficient data (stale gap) and returns counts as new again, with a new `warning_id`, so the unique key doesn't stop a second message.
- The comparison is with the *current* publication, so publishing after a rollback can mark an already alerted Watch as new.
- Every Watch of a first publication is new.

**Message** (draft, `message.py`): area, trigger, evidence band, measurement date, action, "one station, not your borewell". A link only for a public HTTPS address in `PUBLIC_APP_URL`. Twilio sandbox template rules are unverified.

## 7. Provider configuration and activation preconditions

Setting names **[existing]**: `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`; optional `PUBLIC_APP_URL`; in the ignored `backend\.env`, placed by the user. `requirements.py` checks names only and never reads values.

Before any real send: CT-09 agreed and approved; M3-01 applied under its own authorization; verification record and criteria agreed; consent wording approved; user authorization for delivery and the external service (D-13); sandbox recipients joined (S-04); Supabase phone provider set up (S-02); T-AUTH-2a and T-AUTH-2b passed.

## 8. Fixtures for the consumer (Codex)

`backend\config\ct09_vectors.proposal-1.json`, read-only for consumers. `consumer_fixtures` holds synthetic `profiles`, `saved_areas`, `v_my_alert_status` (one row per status; UTC timestamps as PostgREST would return `timestamptz`, to be confirmed against the real database), proposed status wording and a `private_account` matching `PersonalizationService`. Phone numbers appear only masked.

| `PrivateAccount` field | Source |
| --- | --- |
| `phoneMasked` | Session user's phone, masked in the browser as `+91******1234`; never stored |
| `areas`, `availableAreas` | `saved_areas` joined with public `areas` |
| `alertsEnabled` | `profiles.whatsapp_opt_in` and consent version current |
| `borewellProfiles` | `borewell_profiles` with event counts (§2) |
| `deletionRequested` | `deletion_requested_at` not null |

Missing from the interface for M3-04b: last alert status (the view above), consent version, and session restore.

## 9. Open decisions

| ID | Question | Recommendation |
| --- | --- | --- |
| CT09-01 | Who verifies a Watch, by what criteria, and where is the record stored? | A pipeline-only append-only `warning_verifications` table with the fields in `Verification`, written by a named person under the criteria from the Watch verification review; no automatic verification |
| CT09-02 | Verification happens after publication, but TRD §5.6 alerts only in the publishing run, so a verified Watch could never alert. | Amend §5.6: evaluate verified warnings of the current, newest publication in a later manually run alert step, while inputs are fresh; deduplication unchanged |
| CT09-03 | Repeat alerts for the same episode (§6) | At most one alert per user, area and severity band within 14 days unless the band rises; compare with the last alert, not only the last publication |
| CT09-04 | Does an area saved after the warning was issued get it? | No: only areas saved before the alert step that first finds the warning verified; needs `saved_areas.created_at` in the rule (not implemented) |
| CT09-05 | Immediate `unknown` on an ambiguous reply, and the error-code lists | Adopt as in §5; confirm codes against provider documentation before M3-04a |
| CT09-06 | May a retry follow after a newer publication? | No (implemented): only while that warning's publication is current |
| CT09-07 | Time limit for account deletion with manual runs | Promise 7 days and make deletion a separate manual command run when a request exists; or a database-side deletion with no pipeline step |
| CT09-08 | Which credential performs the Admin API deletion? | A separate, manually used admin step; never the routine writer |
| CT09-09 | Consent RPCs, `consent_events`, delivery events and the extra delivery columns | Adopt; they change Schema §3.16 and §5, so need user approval |
| CT09-10 | Retention of delivery and consent history | Delete with the account; keep otherwise for 12 months; aggregate counts only afterwards |
| CT09-11 | Consent text, message wording and language | English draft approved by the user before M3-04a |
| CT09-12 | Block Low-evidence Watches even when verified? | Verification decides; show the evidence band in the message |

## 10. Test status

`backend\tests\test_notify.py`: eligibility vectors, D-09, fail-closed values, severity changes, transitions and idempotency, timeouts, retry limits, crash simulations, withdrawal, rollback and staleness before retry, owner columns, deletion cascade, link and destination safety, and an import check that the package has no network, database or environment access. These are in-memory tests: they don't satisfy T-AUTH-2a or T-AUTH-2b, which need the real tables.
