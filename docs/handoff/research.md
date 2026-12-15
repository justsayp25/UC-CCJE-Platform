# Research Committee handoff (Committee 1)

Code is the standalone "CCJE Research Platform" built for the Dean. No data, no spreadsheet, no logins are in this zip.
Suggested home in the repo: `committees/1-research/`. Shared parts (login, roles, audit, files, PDF, AI) should move to `platform/`.

## 1. Stack
- Python 3, Flask (API + serves the page), waitress (production server), SQLite (`data/ccje.db`).
- Front end: plain JavaScript and CSS in `app/static/` (no framework, no CDN, strict CSP).
- PDF: reportlab. Excel read/write: openpyxl.
- Local AI: Ollama on localhost only. Model is picked by RAM (gemma3:1b / 4b / 12b), default gemma3:4b. Retrieval is TF-IDF over the records, counts come from code (not the model), answers cite sources and stream to the page. Nothing leaves the computer.
- Windows single .exe: PyInstaller (`build-exe.bat`, `build_exe.py`). Must be built on Windows.

## 2. Folders and start
- `run.py` launcher (first run sets up, imports the Excel file if one is beside it, opens the browser)
- `app/server.py` routes, `app/db.py` tables, `app/schema.py` record types, `app/importer.py` Excel import, `app/ai.py` AI, `app/cli.py` helpers
- `app/static/` index.html, app.js, style.css, crest/favicon/icon
- `deploy/` Caddyfile + systemd service, `DEBIAN.md` Linux server notes
- Start: Windows `start.bat`; Mac `start.command`; Linux `./start.sh`; network `start-network.*` or `--host 0.0.0.0`. Needs Python.
- Terminal: `python run.py user NAME --admin` (make/reset login), `import FILE --replace`, `ai-setup`.
- Data goes in `data/` (or `%LOCALAPPDATA%\CCJE-Research-Platform\data` if the folder is read-only). Override with env `CCJE_DATA_DIR`.

## 3. Features
- Import of the research Excel workbook into 6 record types.
- Dashboard: totals and charts (status, year, program, adviser, etc.).
- Lists with search, filter, sort; add, edit, delete records; custom columns shown per type.
- Data quality tab: missing fields and shared Research IDs.
- Per-record file attachments.
- Filtered PDF export (choose columns and filters) and Excel export.
- Local AI chat with sources, per-record summary, and clarifying questions for vague or ambiguous asks.
- Login, change password, Users page, Register with admin approval.
- Audit log of every action, with a Restore button for deleted records.
- Auto backup of the database (30 kept). CCJE seal branding, white/green theme.
- Windows .exe, Mac and Linux launchers, server notes.

## 4. Data model (SQLite)
- `meta(key, value)`: stores the generated schema (JSON), AI notes.
- `users(username PK, display_name, pw_hash, role 'admin'|'user', must_change)`.
- `signups(username PK, display_name, pw_hash, requested_at)`: pending accounts.
- `records(id PK, kind, data JSON, updated_at, updated_by, deleted)`: one table for all record types. Fields live inside `data`.
- `files(id PK, record_id, kind, name, size, uploaded_at, uploaded_by, deleted)`: file bytes are on disk at `data/files/<id>`.
- `audit(id, ts, username, action, kind, record_id, summary, detail JSON)`.
- Record kinds (from the Excel sheets): `student`, `faculty`, `schedule`, `committee`, `training`, `grants`.
  - student: research_id, full_research_title, lead_researcher, co_researchers, program, academic_year, trimester, research_status, research_type, research_agenda_area, sdg_alignment, adviser_mentor, full_paper_link, abstract, and more.
  - faculty: full_name, program, full_research_title, role_in_research, research_status, research_type, academic_year, abstract, and more.
  - schedule: research_id, title, student_researchers, research_adviser, panel_members, date, room_and_schedule.
  - committee: task, priority, status, academic_year, end_date, remarks.
  - training: full_name, training_title, organizer, date_completed, number_of_hours.
  - grants: project_title, project_leader, funding_agency, funding_amount, status.
  - Exact field lists are generated from the workbook headers by `app/schema.py` and kept in `meta.schema`.

## 5. Login and approval now
- Roles: `admin` and `user` only.
- First account is made on the setup page (admin). After that the page closes.
- Admin adds users on the Users page (temporary password, forced change at first sign-in).
- Register link: a person asks for an account (username + password). It sits in `signups` (max 25 pending). An admin approves or rejects. Nobody gets in unapproved.
- Passwords: 10+ characters, hashed (werkzeug). Sessions: cookie, 8 hours, SameSite Strict. 5 failed logins per 10 minutes are blocked. The last admin cannot be removed.
- Records are NOT approval-gated: any signed-in user can add, edit, delete and restore records.

## 6. Excel, PDF, attachments
- Excel: the workbook is read once at setup (`importer.py`, sheet names matched by prefix, about 1000 blank pre-formatted rows skipped). After import, the database is the source of truth. `import --replace` wipes edits and reloads. `/api/export.xlsx` writes it back out. Not a live link to the Google Sheet.
- PDF: `/api/export.pdf?kind=&cols=&q=&<field>=&sort=&dir=`. Landscape A4, repeating header, footer, seal in the header. Uses the same filters as the list.
- Attachments: upload on a record (`/api/records/<kind>/<id>/files`). Allowed: PDF, Word, Excel, PowerPoint, images, text. Checks the extension and the file's first bytes. 25 MB limit. Stored on disk, listed in `files`. Always downloaded as an attachment. Soft delete (uploader or admin). Upload, download and remove are in the audit log.

## 7. Known bugs and gaps
- Roles do not match the main platform (needs Admin, Dean, Program Chair, Committee Head, Faculty).
- No request/approve flow for records. Any signed-in user can add, edit, delete. Main rule says only admins do that and others send change requests; Program Chair validation is not built.
- Accounts use a username and password. No UC email and no emailed code.
- Research data is a single JSON `records` table, not separate typed tables. SQLite only, not tested on PostgreSQL.
- Files are 25 MB max and all in one folder. No full-paper text search; the AI reads titles and abstracts only. Abstracts are mostly empty.
- Excel Import button in the UI was deferred. Import is command line only.
- Google Sheet is not connected.
- AI was tested for retrieval and prompts only. It was not run end to end with a real Ollama model on the Dean's PC.
- Windows .exe can only be built on Windows. It was run once on the Dean's PC. The old v13 zip had the spreadsheet bundled; this one does not, so `build-exe.bat` builds an exe that starts empty unless an xlsx is put beside `build_exe.py` first.
- Python 3 must be installed to use the launchers. The .exe does not need it.
- Rate limit and setup code are in memory only (reset on restart).
