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
- Planned: require a UC email address, verified by an emailed code. Sign-in with UC accounts can come later if UC IT approves it.

## Data
- No data exists yet. The platform needs entry forms first.
- Committees enter their own data. Jesse can also bulk-import from Excel.
- A very large number of files is expected. Files are stored on disk, and the database stores their records.

## Reports
- All reports are in scope: Program of Action, AAR, Endterm Report, Communication Letter, Program Chair's Report, and others.
- Official templates still need to be collected from each committee.

## Hosting
- Now: the Dean's PC. Later: UC servers. See hosting.md.

## Backend (proposed, awaiting confirmation)
- A database (SQLite first, built so it can move to PostgreSQL) instead of spreadsheets.
- Spreadsheets stay as import and export only.

## Timeline
- About 8 months from December 2026, so roughly mid-August 2027.
- Months 1 to 2: foundation (database, accounts, roles, two-step approval, file storage, program workspace).
- Months 2 to 3: PC's Corner and Faculty Development.
- Months 3 to 5: Key Result Area folders for each committee.
- Month 6: reports, templates, PDF export, local AI.
- Month 7: pilot with real users, fixes, data entry.
- Month 8: move to UC servers, training, handover.

## Ownership
- Committees have admin access. Jesse keeps access as the builder.
- To agree in writing with the Dean and UC IT before launch.
