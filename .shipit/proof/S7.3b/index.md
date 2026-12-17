# S7.3b proof

Captured 2026-12-18 (Friday, Asia/Kolkata) in the desktop app's browser pane. Synthetic data
only. The data came from the real command on an empty throwaway database:

```sh
make migrate
make seed-demo        # SEED_DEMO_PASSWORD set to a synthetic value
make seed-demo        # second run: "already exists. Nothing was changed.", exit 2 from make
```

API on port 18300 and web on 13300 against that database, with `STORAGE_ROOT` in a scratch
folder. Both were stopped and the database dropped after capture.

| File | How | Shows |
| --- | --- | --- |
| `dashboard-seeded.png` | Sign in as `desk.demo@x.test` | Farhan Fakename's visit today; follow-ups due: Bina Overdue, Chetan Due today |
| `timeline-demo-thread.png` | Patients, Asha Demopatient, Timeline (page 1) | Newest first: document uploaded, crown follow-up contacted and booked, lab work ready, follow-up pulled forward, root canal visit, lab work added, scaling recall created |
| `timeline-demo-thread-page2.png` | Next (page 2) | Scaling visit (scaling completed, root canal started), first follow-up contacted and booked, consultation arrived with the plan items added, visit booked, patient registered |
| `inventory-alerts-seeded.png` | Sign in as `stock.demo@x.test`, Inventory, Needs attention | Composite A2 Expiring soon, Gloves M Low stock |
| `audit-seeded.png` | Sign in as `admin.demo@x.test`, Audit log | "Audit log" menu item (current), seeded rows from all three staff users, field names only |

Also checked, not pictured: as `stock.demo@x.test`, `/patients` and `/audit` say "You do not
have access."; as admin, `/patients?q=` with 201 letters says "Patients could not be loaded.";
Asha's Care, Documents and the appointment analytics page show the seeded data.
