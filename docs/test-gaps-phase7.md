# Phase 7 test gaps

Found by reading the code on `integration/phase-7-combined` (2026-12-18), not by coverage
tooling. For the web, each feature's source files were checked against the test files that
import them. For the API, each service was checked against the test files that use it, with
a closer read of the riskiest paths (audit, tenancy, roles, the demo thread).

Status is **fixed** (a new test in S7.3b) or **deferred** (with the reason).

## Fixed in S7.3b

| # | Gap | Test |
| --- | --- | --- |
| G1 | Web lab: no test clicked a status change. Mark ready, cancel with its confirm, a stale change, a refused change and a network failure were all untested. | `apps/web/features/lab/lab-flows.test.tsx` ("a lab status change") |
| G2 | Web lab: the clinic list's error and no-access states, its paging, and the row, notice and link helpers had no test. | `lab-flows.test.tsx` ("the clinic lab list", "lab helpers") |
| G3 | Web inventory: the item page's load states (error, no access, saved notice) and the alert badges on list rows had no test. An alert filter with no rows was untested. | `apps/web/features/inventory/inventory-flows.test.tsx` ("the inventory item page", "the inventory alerts") |
| G4 | Web inventory: a stock movement that saves, a "must remove stock" field error and a network failure were untested. Only the refused paths were covered. | `inventory-flows.test.tsx` ("a stock movement") |
| G5 | Web inventory: `inventoryFailure`, the 422 field mapping, history rows and the link parsers had no direct test. | `inventory-flows.test.tsx` ("inventory helpers") |
| G6 | API: nothing failed if an audit row put a value (a name, a phone) in `changed_fields`. Each audit test checked its own rows only. | `apps/api/tests/audit_field_guard.py` (a session-wide guard on every audit insert the suite makes) and `tests/test_audit_changed_fields.py` |
| G7 | API: the M3 loop test covers the visit, follow-up and recall steps, but nothing ran the whole PRODUCT.md demo thread (crown, lab work ready, lab document) through the services. | `apps/api/tests/test_seed_demo.py` |
| G8 | Web: the "Audit log" menu entry is new in this slice. | `apps/web/lib/navigation.test.ts`, `components/main-nav.test.tsx` |

## Deferred

| # | Gap | Reason |
| --- | --- | --- |
| D1 | Web inventory forms: `item-form.tsx`, `category-panel.tsx` and `batch-forms.tsx` are reached through the list and item screen tests (add item, duplicate batch), but item edit, category rename and batch edit are never submitted in a test. | The API refuses bad input and has service and route tests for each. A follow-up test slice can add form tests. |
| D2 | Web care: `label-form.tsx`, `rename-item.tsx`, `field-errors.ts`, `outcomes.ts` and `follow-up-line.tsx` have no test of their own. | Renames and status changes are covered at the API (`test_care_service.py`, `test_care_routes.py`). Lower risk than lab and inventory. |
| D3 | Web documents: `document-row.tsx` and `link-button.tsx` (set and clear a link) have no test of their own. | Linking rules are enforced and tested in the API (`test_document_service.py`). |
| D4 | Web `follow-ups/links.ts`, `recalls/links.ts`, `patients/links.ts`, `patients/field-errors.ts`, `care-session/outcomes.ts` have no direct test. | Small helpers, exercised indirectly through their screens. |
| D5 | Browser end-to-end tests of the demo walk. | No E2E tool is installed. Adding one is a new dependency (a stop in AGENTS.md). The manual walk in `docs/demo-m5.md` stands in for now. |
| D6 | Live WhatsApp / OpenWA delivery. | Needs a live bridge and a test account. Already tracked in `.shipit/open.md`. |
| D7 | `test_appointment_move_concurrency` deadlocked once when several builds shared one database server (seen during S7.3a). | A test-infrastructure issue, not a product gap. It passes alone and in normal runs. |
