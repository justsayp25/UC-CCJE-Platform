# Decisions

Updated 2026-12-15. Every session follows these.

## Role of the main session
- It links all the committees. It owns `platform/`, the shared structure, and the overview dashboard for the Dean and admin.
- Committee sessions work only in their own committee folder.

## Scope
- The whole CCJE, including Forensic Science. Programs so far: Criminology and Forensic Science (confirm if there are others).
- Each program has its own workspace with the six sections in [program-structure.md](program-structure.md).
- Users: faculty, committee heads, Program Chairs, and the Dean.

## Roles and what they see
- **Dean:** sees everything across the college. Gives the final approval.
- **Admin (Jesse):** sees everything, for maintenance and to find problems. Same access as the Dean.
- **Program Chair:** sees only the committees under them, not everything.
- **Committee head:** manages and approves items in their committee.
- **Faculty:** submit items.
- Which committees sit under which Program Chair is not known yet. Make it assignable in the admin screen.

## Approval
- Faculty, then committee head, then Program Chair, then Dean, then published.
- Assumed from Jesse's "yes". Confirm if the Program Chair step should not be there.
- An item can be returned with comments at any step.

## Committees
- Faculty training belongs to Faculty Development (committee 5), not Research. It is in the Research app now and should move.
- Committee tasks in the Research app are treated as the Program of Action for now (provisional).
- Tracer goes under Alumni. Internship and Library go under Other Programs.
- The trimester folders (Program of Action, AAR, Endterm Report, Communication Letter, Others) apply to every KRA.

## Accounts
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
- Names of committee heads and Program Chairs are not available yet.
- Build roles first. Assign people in the admin screen later.

## Hosting
- Now: the Dean's PC (about 500 GB SSD). Later: UC servers. See [hosting.md](hosting.md).
- Keep files on disk and plan an external backup drive larger than the data.

## Backend (confirmed)
- A database instead of spreadsheets: SQLite first, built so it can move to PostgreSQL when the platform moves to UC servers.
- Spreadsheets stay as import and export only.

## Timeline
- About 8 months from December 2026, so roughly mid-August 2027.
- Months 1 to 2: foundation (database, accounts, roles, approval flow, file storage, program workspace).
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

## Design
One shared canvas and one set of tokens for all committees. Rules in [design.md](design.md).
