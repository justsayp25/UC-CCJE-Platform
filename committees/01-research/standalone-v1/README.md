# CCJE Research Platform

A private dashboard for the CCJE research repository, with a local AI assistant.
Runs on one computer. Nothing is sent online: no cloud, no CDN, no online AI.

## Start it

- **Windows:** put the Excel file in this folder and double-click `start.bat`.
- **Linux / Mac:** `./start.sh`

The first time, it sets itself up, loads the Excel file, and opens the dashboard in your browser.
The page asks you to create the first account (the administrator). That page closes once it's used.
After that, the same double-click just starts it. Leave the window open while using it.

Needs Python installed first (python.org, tick "Add python.exe to PATH"). That's the one thing it can't install for you.

Other people: the administrator adds them on the **Users** page. Each person gets a temporary password and
chooses their own the first time they sign in. People can also ask for an account with Register; an administrator must approve it.

Other things you can do (type these in a terminal in this folder, with `python run.py` in front on Linux/Mac
or `start.bat` in front on Windows):

| Command | What it does |
|---|---|
| `user debbie --admin` | recovery: make or reset an account from the terminal (e.g. a forgotten admin password) |
| `import "file.xlsx" --replace` | reload the spreadsheet (edits made in the dashboard are replaced) |
| `ai-setup` | download the AI model (install Ollama first, from ollama.com) |
| `--host 0.0.0.0` | let other computers on the network open it (see Safety) |

## The AI

Install Ollama from ollama.com, then run `ai-setup` once (downloads about 3.3 GB). After that, **Ask AI**
and **Summarize with AI** work. Questions and records never leave this computer.
Smaller computers (8 GB RAM, no graphics card): `ai-setup gemma3:1b`.

The AI answers only from the records and lists the ones it used. Counts are calculated exactly, not guessed.
Most records have no abstract yet, so summaries are based on titles until abstracts are added.
It can still be wrong, so check the records it cites.

## Safety

- Only people the administrator adds can sign in. There are no default accounts and no self-registration.
- If the first-account page is opened from another computer, it needs the setup code printed in the start-up window.
- By default only this computer can open the dashboard. If you use `--host 0.0.0.0` so the Dean can open it
  from another computer, do it only on a trusted network, and see `DEBIAN.md` for putting HTTPS in front.
- `data/` holds the database and logins. Treat it like the spreadsheet itself. It is excluded from git.
- Every sign-in, edit, delete, export and AI question is in the Activity log. Deletes can be restored.

## Files

- `data/ccje.db` the database, with automatic backups in `data/backups` (last 30)
- `app/` the code (safe to put on GitHub)
- `DEBIAN.md`, `deploy/` running it on a Debian server

## Registering and other computers

- **Register:** the sign-in page has a Register link. Requests wait in *Users → Waiting for approval* until an administrator approves or rejects them. Nobody gets in without approval.
- **Other computers:** start with `start-network.bat` (Windows) or `python3 run.py --network`. It prints the address to type on other computers, e.g. `http://192.168.1.20:5000`. Allow "Private networks" if Windows Firewall asks. Use HTTPS (see DEBIAN.md) for real use, so passwords aren't sent in plain text.

## PDF export, attachments, AI follow-up questions

- **Export PDF:** on any table, set the search and filters, click **Export PDF**, tick the details you want, and download. The PDF shows the filters used, who prepared it and when.
- **Attachments:** open a record and use **Attachments** at the bottom (PDF, Word, Excel, PowerPoint, images, text; up to 25 MB). Files are stored in `data/files/` on the host computer, so back up the whole `data` folder. Downloads and removals are written to the Activity log.
- **Ask AI:** if a question is unclear (for example "summarize", or a surname shared by several people) the AI asks which one you mean before answering.

## Mac

1. Install Python 3 from python.org (the macOS installer). 
2. Unzip the folder. Double-click **`start.command`** (use **`start-network.command`** to let other computers open it).
3. First time only, macOS may say it can't verify the file: right-click it, choose **Open**, then **Open** again. If double-clicking does nothing, open Terminal, type `bash ` (with a space), drag the file into the window and press Enter.
4. macOS uses port 5000 for AirPlay, so the platform may pick 5001 instead. The window shows the exact address.

## One-file program for Windows (the .exe)

On a Windows PC that has Python, double-click **`build-exe.bat`** once. It makes `dist\CCJE-Research-Platform.exe`
(the spreadsheet is inside it, so it starts with the data). Copy the contents of `dist` to the other PC and follow
`INSTALL-DEAN.txt`. The other PC does not need Python. Data is saved in a `data` folder next to the .exe.

**Later, as a server:** the same program works as a server (`CCJE-Research-Platform.exe --network`, or the Debian
setup in `DEBIAN.md` for something always-on and reachable beyond one computer). Nothing needs to change in the app for that.
