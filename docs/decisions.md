# Decisions

Confirmed by Jesse on 2026-12-15 unless marked otherwise. Every session follows these.

## Scope
- Criminology program only, for now.
- Users: the whole Criminology faculty, plus committee heads, Program Chair, and the Dean.

## Approval
- Each committee head approves items in their committee.
- The Dean gives the final approval overall.
- Admins: the Dean and Jesse. Both can do maintenance.

## Accounts
- Users create their own accounts.
- Now: accounts made by users, with a UC email address verified by an emailed code.
- Later: migrate to sign-in with UC accounts, if UC IT approves it.

## Data
- No data exists yet. The platform needs entry forms first.
- Committees enter their own data. Jesse can also bulk-import from Excel.
- A very large number of files is expected. Files are stored on disk, and the database stores their records.

## Reports
- All reports are in scope: Program of Action, AAR, Endterm Report, Communication Letter, Program Chair's Report, and others.
- No official templates yet. The committees only provided the program flowchart. They will provide templates later.
- Build reports as configurable templates, so official formats can be added without code changes.

## People
- Names of committee heads and the Program Chair are not available yet.
- Build roles first (Admin, Dean, Program Chair, Committee Head, Faculty). Assign people in the admin screen later.

## Hosting
- Now: the Dean's PC (about 500 GB SSD). Later: UC servers. See hosting.md.
- Keep files on disk and plan an external backup drive larger than the data.

## Backend (confirmed 2026-12-15)
- A database instead of spreadsheets: SQLite first, built so it can move to PostgreSQL when the platform moves to UC servers.
- Spreadsheets stay as import and export only.

## Timeline
- About 8 months from December 2026, so roughly mid-August 2027.
- Months 1 to 2: foundation (database, accounts, roles, two-step approval, file storage, program workspace).
- Months 2 to 3: PC's Corner and Faculty Development.
- Months 3 to 5: Key Result Area folders for each committee.
- Month 6: reports, templates, PDF export, local AI.
- Month 7: pilot with real users, fixes, data entry.
- Month 8: move to UC servers, training, handover.

## Confidentiality
- Jesse has a signed NDA for this work.

## Ownership
- Committees have admin access. Jesse keeps access as the builder.
- To agree in writing with the Dean and UC IT before launch.
