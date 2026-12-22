# M5 demo

One synthetic clinic, seeded through the service layer, walked by role. No clinical notes. No
real patient data: every name and phone comes from the fixed list in
`apps/api/scripts/seed_demo.py`, and phones are in the reserved `90000…` range.

`docs/demo-m3.md` is the older hand-built M3 walk and stays as it is.

## Setup

1. Start from an empty local database. From the repo root:

   ```sh
   make db-up
   make migrate
   make seed-demo
   ```

   The command refuses a database that is not on this machine, because it creates working
   logins. `SEED_DEMO_ALLOW_REMOTE=1` overrides that.

   The password comes from `SEED_DEMO_PASSWORD`, or a prompt. It is never an argument.
   The command prints only the four emails and their roles:

   | Email | Role |
   | --- | --- |
   | `desk.demo@x.test` | receptionist |
   | `doctor.demo@x.test` | clinician |
   | `stock.demo@x.test` | inventory_admin |
   | `admin.demo@x.test` | clinic_admin |

   Running `make seed-demo` again prints "Synthetic Demo Clinic already exists. Nothing was
   changed." and exits non-zero. There is no reset command. To start over, use a new
   empty database.

2. `make dev` (or `make api-dev` and `make web-dev`). Open `http://localhost:3000/login`.

Dates are relative to the day you seed. The demo patient's thread runs over the last four
weeks. Below, "today" is the day you seeded. If you seeded on a Sunday, the clinic is closed
and there is no visit for today.

## The demo thread (PRODUCT.md)

The demo patient is **Asha Demopatient (P-0001)**. Her timeline holds, oldest first:

1. A Consultation booked and arrived, about four weeks ago. The plan "Demo treatment plan" is
   written with Scaling, Root canal and Crown.
2. A Scaling visit a week later: Scaling completed (a six-month Scaling recall is created)
   and Root canal started.
3. The root-canal follow-up is contacted and the second visit booked. At that visit Root
   canal is completed and Crown started. Crown lab work is added.
4. The lab work is marked Ready, which pulls the open follow-up forward.
5. The follow-up is contacted and a Crown visit booked for a few days from now. The lab
   result (`synthetic-crown-lab-result.pdf`) is stored and linked to the lab work.

The other patients fill the queues: Bina Testpatient (follow-up overdue), Chetan
Sampleperson (follow-up due today), Divya Placeholder (Scaling recall overdue), Esha
Mockname (visit booked in the next two days), Farhan Fakename (visit today), Gauri Notreal (a finished
consultation, nothing open).

## As the desk (receptionist)

Sign in as `desk.demo@x.test`.

1. **Dashboard.** Today's appointments shows Farhan Fakename, Consultation with Dr Demo
   Clinician, Scheduled. Needs your attention shows Follow-ups due: 2 (Bina Testpatient
   Overdue, Chetan Sampleperson Due today), Recall queue 1 due, Lab coordination 1 open,
   Reminders 1 due. The menu has no Inventory and no Audit log.
2. **Follow-ups.** Due lists Bina (Overdue, Scheduled) and Chetan (Due today, Scheduled), each
   with Mark contacted, Book visit, Documents and Cancel follow-up. Asha is not here: her
   follow-up is Booked.
3. **Recalls.** Due lists Divya Placeholder, Recall type Scaling, Timing Overdue, Scheduled.
   All open also shows Asha's Scaling recall, due in about five months.
4. **Reminders.** One pending reminder for Asha's Crown visit, with Complete and Cancel.
5. **Lab.** Open lists Asha, Crown, Ready, with Documents, Mark collected and Cancel.
6. **Patients**, then Asha. Overview shows Upcoming appointments: the Crown visit with
   Dr Demo Clinician. **Timeline** is newest first: page 1 starts with Document uploaded,
   Follow-up booked, Visit booked (Crown visit), Follow-up contacted, then Lab work ready and
   Follow-up updated. Page 2 ends with Visit booked (Consultation) and Patient registered.
7. **A validation state from S7.2.** Open `/patients?q=` followed by 201 letters (the search
   box itself stops at 200). The page says "Patients could not be loaded." and shows no rows
   and no echo of the text.

## As the clinician

Sign in as `doctor.demo@x.test`.

1. **Calendar.** Today shows Farhan's Consultation, Scheduled. Move to the Crown visit's day:
   Asha's Crown visit is there, Scheduled.
2. **Asha, Care.** The line reads Follow-up due (the lab-ready date), Booked. Demo treatment
   plan: Scaling Completed, Root canal Completed, Crown Started.
3. **Asha, Documents.** `synthetic-crown-lab-result.pdf`, PDF, linked to "Lab work: Crown,
   Ready". Download works.
4. **Analytics** (from the dashboard). The last 30 days show 7 appointments, 6 completed, 1
   scheduled (fewer if you seeded on a Sunday). Care and follow-up analytics has data too.
5. The menu has Inventory (read only for a clinician) and no Audit log.

## As the inventory admin

Sign in as `stock.demo@x.test`.

1. The menu shows only Dashboard, Inventory and Status.
2. **Inventory**, then Needs attention. Two rows: Composite A2 (Expiring soon, expires in ten
   days) and Gloves M (Low stock: 4 against a threshold of 10). All also lists Anaesthetic
   cartridge with no alert.
3. **A role denial from S7.1.** Open `/patients`. The page says "You do not have access." and
   lists no patients. `/audit` says the same.

## As the clinic admin

Sign in as `admin.demo@x.test`.

1. The menu shows every entry, with **Audit log** just above Status.
2. **Audit log.** The last 7 days, newest first. Every seeded record is there, 50 rows at a
   time; choose **Load more** or filter by record type to reach the rest: patients,
   appointments (Created and Status changed with field `status`), care plan and items, care
   sessions, follow-ups (Updated with `due on`), recalls, lab work, the document, the
   reminder and the inventory records. Who shows Demo Desk, Dr Demo Clinician or Demo Stock
   Keeper. Changed fields show field names only, never values.

   The audit time is when the seed ran, not the story's date. The seed is one transaction,
   so every row has the same time. The timeline is where the story's dates show.
3. Choose Record type Lab work, Apply: the Crown lab work's Created and Status changed rows.
4. A From date after the To date, Apply: the validation message, and no table.

## Messaging (optional)

WhatsApp is not seeded: it needs a live bridge. See `docs/openwa-messaging.md` if you have
one set up. The rest of the demo does not depend on it.
