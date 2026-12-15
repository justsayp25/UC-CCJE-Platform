# Pinned AI assistant

Working name: **Locard**, after Edmond Locard, the forensic pioneer ("every contact leaves a trace"). Also reads as LOcal assistant for Research and Documents. Not final. The name is one setting, so it is easy to change.

## Where it lives
Built once in `platform/`. Every committee gets it for free. No committee builds its own.
- **Button:** a floating "Ask Locard" button, bottom right, on every screen.
- **Shortcut:** Ctrl J opens it. Ctrl K stays as search.
- **Search box:** says "Search or ask Locard". Typing a question there offers to ask it.
- **Not in the sidebar.** Each committee shapes its own sidebar, so the AI must not depend on it.

## How it works
- Opens as a panel on the right (see `Locard-Panel` on the canvas). Open full page for long chats (`Research-AskAI`).
- **Knows where you are.** A "Looking at" switch: This page, this committee, or everything I can see.
- **Only uses records the person is allowed to see.** A Program Chair does not get answers from other committees.
- **Cites its sources.** Numbered citations that open the record. Asks a short question when the request is vague.
- **Local only.** Runs through Ollama on the host machine. Nothing goes to a cloud service.
- **Honest.** Says when a record has no abstract or full paper. Shows a note that it can make mistakes.
- **Private history.** Each person's chats are kept per user and can be cleared.

## Needs from platform/
Chat panel component, scope switch, permission-aware record search, citations, per-user history, model picker (admin). Committees only register what can be searched.
