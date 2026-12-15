# 1. Research Committee

**Status:** Built. Moving into this repository.

## Scope

- Research repository of the college
- Dashboard with filtering and PDF export
- File attachments on each record
- Local AI summaries with follow-up questions
- Full papers in the database
- Program Chair validation before publishing

## Code

`standalone-v1/` is the standalone research platform built for the Dean (Python, Flask, SQLite, local AI). It works on its own. Its shared parts (login, roles, audit, files, PDF, AI) are being moved into `platform/`, and the research-specific parts will stay here. Handoff notes: [docs/handoff/research.md](../../docs/handoff/research.md).

## Next

- Move existing code here
- Store full papers
- Add Program Chair validation
- Import from the live spreadsheet (needs permission)
