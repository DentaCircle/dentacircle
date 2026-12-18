# Open items

- **Automatic first-contact WhatsApp invitations.** The pinned OpenWA bridge fails to send
  the first invitation when no chat exists, even for the saved test contact. Invitations to
  an existing chat and patient-initiated BOOK were verified live. Next action: investigate a
  supported provider path or Meta integration in [S5.2c](slices/S5.2c-first-contact-invitations.md), then test first
  contact with dedicated test phones. Until then, ask the patient to message BOOK first.

- **Appointment status undo.** A mistaken arrived, no-show, start or complete cannot be reversed
  from the calendar. Care sessions do not undo the visit either. Next action: a small slice
  if the desk needs it.
- **Care item status undo.** A mistaken start, complete or cancel on a care item cannot be
  reversed. Next action: same as appointment status undo, or a paired slice if the desk asks.
- **`get_or_create_clinic` matches by display name.** The name is not unique, not trimmed,
  and case-sensitive. Fine for one dev clinic; fragile for multi-clinic provisioning. Next
  action: decide in a later slice whether `create-user` should take `--clinic-id` or a
  stable slug instead.
- **Patient “registered” date on detail.** The UI shows the `YYYY-MM-DD` prefix of
  `created_at` (UTC), not the clinic timezone. Next action: revisit when front desk reports
  wrong calendar day near midnight.
- **`patient_id` on upcoming appointments.** `GET /patients/{id}/appointments` includes
  `patient_id` on each row though the S1.3 brief did not require it. Next action: remove in
  a small API tidy-up if you want the response minimal, or keep for shared appointment shapes.
- **Next dev proxy after a >10 MB body.** A request larger than Next's default proxy limit can
  leave the connection unusable for the next call through `:3000/api`. S3.1 relies on the
  8 MiB API limit and the browser pre-check. Next action: decide in hardening whether to
  raise `proxyClientMaxBodySize` or document the limit for operators.
- **S5.1 live OpenWA verification.** Dedicated test phones verified pairing, incoming replies
  and sends to an existing conversation. Disconnect/reconnect behavior and provider licence
  requirements need a separate live check. First-contact sending is tracked above. Next action:
  exercise restart and disconnect recovery using test phones, with synthetic data only.
- **Analytics reads the full appointment history.** `GET /analytics/appointments` loads every
  appointment row for the clinic to find first recorded attendance. Fine for the demo. Next
  action: measure with realistic volumes before a pilot, and move the first-attendance lookup
  into SQL if it is slow.
- **Care analytics scans the clinic's timeline window.** `GET /analytics/care-follow-ups`
  counts steps in SQL, but the timeline index starts with `clinic_id` and has no
  `occurred_at` prefix, so a range reads every clinic step in it. Fine for the demo. Next
  action: measure with realistic volumes before a pilot; any new index needs a brief.
- **"Opened" follow-ups include automatic ones.** The care report counts every
  `follow_up_created`, including follow-ups opened when a visit completes with care left or
  when lab work is ready. Next action: confirm with the desk; split by source only in a new
  slice (source breakdown was out of scope for S6.4).
- **Error page `retry` prop.** S7.2's `app/(app)/error.tsx` calls `router.refresh()` and
  `reset()`. Next 16.3 has a stable `retry` prop that does both. Next action: switch in a
  small tidy-up if wanted; it is a one-line change.
- **Recall contacted button stays disabled after navigating.** S7.2a made it match the
  follow-up button so a second click during the queue reload cannot send twice. Next action:
  confirm in review or revert that one line.
- **`markRecallContacted` is unused.** S7.2a moved both contacted buttons to
  `features/contacted/mark-contacted.ts`. Next action: delete it in a tidy-up.
- **Accessible field errors.** Form fields do not mark errors for screen readers consistently;
  left out of S7.2. Next action: a small accessibility slice.
- **Mobile proof for S7.2 and S7.2a.** The error panel, loading skeleton and contacted states
  were not captured at phone width. Next action: capture during the M5 demo run.
- **Load-sensitive API tests.** `test_taken_slot_keeps_incoming_message_and_does_not_partially_book`
  and `test_two_moves_into_one_slot_yield_one_success` each failed once while several suites
  shared one PostgreSQL, and pass alone. Next action: if either fails again on a quiet run, fix
  its timing like `fix/automatic-dispatch-test-timing` did.
- **Shared role lists.** Role lists live in each feature's `access.ts` and each API route.
  Next action: consider one shared module only if the roles change again.
