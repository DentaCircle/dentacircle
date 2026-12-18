# ROADMAP.md

The tracker. Phases are made of slices. A slice is one reviewable change, about half a day
to a day of work, with a visible result. Tick a slice only after `/ship-seal`.

**Now:** Phase 7 is built and sealed; next is to merge the Phase 7 PRs, then reassess MAINT-1 and the S5.2c draft. S7.1, S7.2, S7.2a, S7.3a and S7.3b sealed 2026-12-18; M5 is reached when those PRs merge. S6.4 sealed 2026-12-13 (PR stacked on #47). S6.3 sealed 2026-12-09. S5.2 sealed 2026-12-08. S6.2 sealed 2026-11-14. S6.1 sealed 2026-11-12. S5.3 sealed 2026-11-11. S5.1 sealed 2026-11-03. S4.4 sealed 2026-10-31. S4.3 sealed 2026-10-26. S4.2 sealed 2026-10-26. S4.1 sealed 2026-10-25. M1 reached 2026-10-06. M3 reached 2026-10-21. S2.8 sealed 2026-10-21. S3.1 sealed 2026-10-23. S3.2 sealed 2026-10-23. S3.3 sealed 2026-10-24.

Milestones are demoable. Each one is a real stopping point.

- **M1 Walking skeleton:** login works, one clinic-scoped screen reads real data, CI is green.
- **M2 Front desk:** patients and appointments are usable day to day.
- **M3 Core loop:** the loop in PRODUCT.md works end to end. This is the first real demo.
- **M4 Connected clinic:** documents, lab, inventory, messages, dashboard.
- **M5 Pilot ready:** roles, audit viewer, synthetic seed data, demo script, hardening.

## Phase 0: Foundation (M1)

- [x] S0.1 Repo, tooling, CI: monorepo, linters, type checks, test runners, Docker Compose with PostgreSQL
- [x] S0.2 API skeleton: FastAPI app, config, logging, error format, health check, Alembic baseline, test harness
- [x] S0.3 Web skeleton: Next.js shell, layout, navigation, typed API client, first component tests
- [x] S0.4 Auth and tenancy: Clinic, User, Role, login, session, `clinic_id` scoping helper, role check dependency
- [x] S0.5 Walking skeleton: login page, Next rewrite for `/api`, one authenticated screen backed by the DB, running with one command (deployment optional)

## Phase 1: Patients and appointments (M2)

- [x] S1.0 Clinic day: one clinic, timezone (Asia/Kolkata), weekly working hours, default appointment duration, appointment types. No rooms, no per-clinician rotas, no settings screen
- [x] S1.1 Patients: create, list, search by name, phone and ID, pagination, audit events on write
- [x] S1.2 Patient detail: overview, edit, status, audit events on write
- [x] S1.3 Book appointment: model, availability from the clinic day, clinician assignment, no overlapping appointments for one clinician enforced by a database constraint
- [x] S1.4 Calendar: day and week views, reschedule, cancel
- [x] S1.5 Appointment status flow: arrived, in progress, completed, no-show, plus audit events

## Phase 2: Care, follow-ups, recalls (M3)

- [x] S2.1a Care plan and care items: plan per patient, items with planned, started, completed and cancelled, audit events
- [x] S2.1b Care sessions, recorded against an arrived or in progress appointment, moving items through the S2.1a status method
- [x] S2.2 Incomplete care: detect it and create or update the patient's follow-up, so it feeds the one coordinator queue instead of a second list
- [x] S2.3 Follow-ups: manual create, plus the clinician-set due date on completion
- [x] S2.4 Coordinator queue: follow-ups with due and overdue calculated from the date, mark contacted, book from the queue
- [x] S2.4b Close follow-ups: completing the booked visit completes its follow-up before S2.2 runs, cancelling or no-show on that visit releases it to contacted, plus a cancel action on the queue
- [x] S2.5 Recalls: rules, due dates, a separate list, and the same contacted, book, cancel and close actions as follow-ups
- [x] S2.6 Patient timeline: one chronological view of everything above
- [x] S2.7 Core loop check: end-to-end test and a written click-through of the M3 demo
- [x] S2.8 Appointment client maintenance: shared transport and availability lifecycle hardening

## Phase 3: Documents and lab (M4)

- [x] S3.1 Document upload behind a storage interface, attached to a patient
- [x] S3.2 Document viewer, link documents to follow-ups and appointments
- [x] S3.3 Lab work: record, statuses, patient and lab views

## Phase 4: Inventory (M4)

- [x] S4.1 Inventory items, categories, batches, expiry
- [x] S4.2 Restock and transactions (append-only)
- [x] S4.3 Procedure resource rules and consumption when a visit is completed
- [x] S4.4 Alerts: low stock, expiring soon, out of stock

## Phase 5: Messages and reminders (M4)

- [x] [S5.1 Local WhatsApp inbox](.shipit/slices/S5.1-openwa-inbox.md): replaceable messaging provider interface, local OpenWA adapter and inbox; live account verification deferred
- [x] [S5.2 WhatsApp booking](.shipit/slices/S5.2-coordinator-booking.md): patient starts a chat or answers an invitation, picks a slot and the appointment is booked (S5.2a and S5.2b)
- [ ] [S5.2c First-contact invitations](.shipit/slices/S5.2c-first-contact-invitations.md): investigate and support automatic invitations when no WhatsApp conversation exists
- [x] [S5.3 Reminders](.shipit/slices/done/S5.3-reminders.md): staff-scheduled appointment reminders with due and pending queues

## Phase 6: Dashboard and analytics (M4)

- [x] S6.1 Dashboard: today's appointments and attention queues, every number clickable
- [x] [S6.2 Inventory attention on the dashboard](.shipit/slices/done/S6.2-inventory-dashboard.md)
- [x] [S6.3 Footfall and appointment analytics](.shipit/slices/done/S6.3-appointment-analytics.md)
- [x] [S6.4 Care and follow-up analytics](.shipit/slices/done/S6.4-care-follow-up-analytics.md)

## Phase 7: Roles and hardening (M5)

- [x] [S7.1 Role-based navigation and access review](.shipit/slices/done/S7.1-role-access-review.md): every API route's roles pinned and swept for 403 and 401; the nav shows each role only what it can open
- [x] [S7.2 Validation, empty states, error states](.shipit/slices/done/S7.2-validation-empty-error-states.md): unknown fields refused, bounded login and search input, a shared five-second timeout on client actions, page errors inside the app shell
- [x] [S7.2a Contacted request maintenance](.shipit/slices/done/S7.2a-contacted-request-maintenance.md): accurate inactive-patient feedback and bounded requests for follow-up and recall contacted actions
- [x] S7.3 Audit log viewer, test gaps, seed data, demo script, split into [S7.3a Audit log viewer](.shipit/slices/done/S7.3a-audit-log-viewer.md) and [S7.3b Test gaps, seed data, demo script](.shipit/slices/done/S7.3b-test-gaps-seed-demo.md)

## Optional maintenance after the roadmap

These are not prerequisites for roadmap slices or M5. Reassess and approve each draft
against the current code before scheduling it.

- [MAINT-1 Appointment booking ownership](.shipit/slices/deferred/MAINT-1-appointment-booking-ownership.md): behavior-preserving removal of the booking dependency cycle; deferred until Phase 7 is complete, or explicitly reprioritized when booking next changes.

## Cut candidates

Billing, invoices, payments and financial analytics are out of this roadmap, not cut
candidates. See the non-goals in PRODUCT.md.

Drop these first if time runs short: medicines as a separate module, patient-behavior
analytics, supplier management.

## Notes

- Interface polish slices UI.1 to UI.7 (briefs in `.shipit/slices/`) sit outside the phases.
  All seven merged together in PR 32 on 2026-10-28.

- The spec puts RBAC and audit in the last phase. Here role checks start in S0.4, audit
  events start with the first patient write in S1.1, and Phase 7 is a review, not a
  first build. S7.3 builds only the audit viewer.
- Simulated messaging is in Phase 5. Until then, "patient contacted" in S2.4 is a manual
  status the coordinator sets.
- S1.4 and S2.1 are the slices most likely to be too big. Split them when the brief is
  written if the acceptance criteria do not fit one review. S2.1 was split into S2.1a
  and S2.1b for that reason.
- Lab work in S3.3 uses pending, collected, ready and cancelled. Ready is what puts the
  patient back on the follow-up queue. The spec's longer status list can wait.
- The spec's 220 to 300 hour estimate is optimistic. Track actual hours per slice for the
  first two phases, then rescale the rest.
