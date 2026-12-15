#!/usr/bin/env python3
"""CCJE Research Platform. One command does everything:

    python run.py                 set up (first time), then start the dashboard
    python run.py user NAME       add a login, or reset a forgotten password (add --admin for an admin)
    python run.py import FILE     load a spreadsheet (add --replace to reload)
    python run.py ai-setup        install Ollama if needed and download an AI model that fits this computer

Options for start:  --network (let other computers open it)   --port 5000   --no-browser   --secure-cookies
"""
import argparse
import getpass
import glob
import os
import subprocess
import sys
import threading
import time
import webbrowser

FROZEN = getattr(sys, "frozen", False)          # True when running as the packaged .exe
BUNDLE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
# Packaged: keep data next to the .exe. Otherwise: next to this script.
ROOT = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
VENV = os.path.join(ROOT, ".venv")


def ensure_env():
    """Create .venv and install requirements the first time, then re-run this script inside it."""
    if FROZEN or os.environ.get("CCJE_BOOTSTRAPPED") == "1":
        return
    exe = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
    if not os.path.exists(exe):
        print("First run: setting things up (about a minute)...")
        try:
            subprocess.check_call([sys.executable, "-m", "venv", VENV])
        except subprocess.CalledProcessError:
            sys.exit("Could not create the Python environment.\n"
                     "On Debian/Ubuntu run:  sudo apt install python3-venv   then try again.")
    probe = subprocess.run([exe, "-c", "import flask, openpyxl, waitress"], capture_output=True)
    if probe.returncode != 0:
        print("Installing requirements...")
        if subprocess.call([exe, "-m", "pip", "install", "-q", "-r", "requirements.txt"]) != 0:
            sys.exit("Could not install requirements. Check the internet connection and try again.")
    os.environ["CCJE_BOOTSTRAPPED"] = "1"
    sys.exit(subprocess.call([exe, os.path.join(ROOT, "run.py")] + sys.argv[1:]))


def ask_password():
    while True:
        pw = getpass.getpass("  Password (10+ characters, nothing shows as you type): ")
        if len(pw) < 10:
            print("  Too short. Try again.")
            continue
        if pw != getpass.getpass("  Repeat password: "):
            print("  They didn't match. Try again.")
            continue
        return pw


def make_user(name=None, admin=False):
    from app import cli
    if not name:
        name = input("  Username (e.g. debbie): ").strip().lower()
    if not name:
        return
    display = input(f"  Name to show on screen [{name}]: ").strip() or name
    cli.save_user(name, display, ask_password(), admin)
    print(f"  Saved login for '{name}'.\n")


def find_xlsx():
    ok = lambda f: not os.path.basename(f).startswith("~$")
    here = [f for f in glob.glob(os.path.join(ROOT, "*.xlsx")) if ok(f)]
    # The packaged .exe carries a copy of the spreadsheet; it is only used when no other one sits beside it.
    return here or [f for f in glob.glob(os.path.join(BUNDLE, "seed", "*.xlsx")) if ok(f)]


def do_import(path, replace=False):
    from app import cli
    print(f"Importing {os.path.basename(path)} ...")
    for label, n in cli.import_workbook(path, replace).items():
        print(f"  {label:<20} {n:>4}")
    print()


def first_run_checks():
    from app import cli
    if cli.record_count() == 0:
        files = find_xlsx()
        if len(files) == 1:
            do_import(files[0])
        elif len(files) > 1:
            print("More than one spreadsheet is in this folder:")
            for i, f in enumerate(files, 1):
                print(f"  {i}. {os.path.basename(f)}")
            do_import(files[int(input("Which number? ")) - 1])
        else:
            print("No data loaded. Copy the Excel file next to this program, then start it again.\n")


def ram_gb():
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("m", ctypes.c_ulong), ("total", ctypes.c_ulonglong)] + \
                           [(n, ctypes.c_ulonglong) for n in ("a", "b", "c", "d", "e", "f")]
            ms = MS(); ms.l = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            return ms.total / 2**30
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])) / 2**30
        with open("/proc/meminfo") as f:
            return int(f.readline().split()[1]) / 2**20
    except Exception:
        return 8.0


def find_ollama():
    import shutil
    p = shutil.which("ollama")
    if p:
        return p
    for c in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
              "/usr/local/bin/ollama", "/opt/homebrew/bin/ollama", "/Applications/Ollama.app/Contents/Resources/ollama"):
        if os.path.exists(c):
            return c
    return None


def _ollama_up():
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2).read()
        return True
    except Exception:
        return False


def ai_setup(model=None):
    """Install Ollama if needed, pick a model that fits this computer, download it."""
    import shutil
    from app import ai
    ram = ram_gb()
    if not model:
        model = "gemma3:12b" if ram >= 28 else "gemma3:4b" if ram >= 11 else "gemma3:1b"
    print(f"This computer has about {ram:.0f} GB of memory. AI model chosen: {model}")
    if model.endswith(":1b"):
        print("(That is a small model. Answers will be basic. 16 GB of memory or more is recommended.)")
    ol = find_ollama()
    if not ol and os.name == "nt" and shutil.which("winget"):
        print("Installing Ollama (the program that runs the AI on this computer)...")
        subprocess.call(["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-source-agreements", "--accept-package-agreements"])
        ol = find_ollama()
    if not ol:
        print("\nOllama is not installed yet. Opening its download page.")
        print("Install it (click Next / Install), then run this again.")
        webbrowser.open("https://ollama.com/download")
        return 1
    if not _ollama_up():
        print("Starting Ollama...")
        flags = 0x08000000 if os.name == "nt" else 0   # no extra window
        subprocess.Popen([ol, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        for _ in range(20):
            time.sleep(1)
            if _ollama_up():
                break
    ai.save_model(model)
    print(f"Downloading {model}. This is a large download (a few GB) and needs internet, once...\n")
    rc = subprocess.call([ol, "pull", model])
    print("\nAI is ready. Start (or restart) the platform and open Ask AI." if rc == 0 else "\nThe download did not finish. Check the internet and run this again.")
    return rc


def free_port(host, port):
    """macOS uses port 5000 for AirPlay, so if the port is taken, quietly use the next free one."""
    import socket
    for p in range(port, port + 20):
        sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sk.bind((host, p))
            return p
        except OSError:
            continue
        finally:
            sk.close()
    return port


def lan_ips():
    import socket
    ips = set()
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sk.connect(("10.255.255.255", 1))
        ips.add(sk.getsockname()[0])
        sk.close()
    except OSError:
        pass
    try:
        ips.update(i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except OSError:
        pass
    return sorted(i for i in ips if not i.startswith("127."))


def start(a):
    if a.network:
        a.host = "0.0.0.0"
    from app import ai, cli, db
    if a.secure_cookies:
        os.environ["CCJE_HTTPS"] = "1"
    first_run_checks()
    db.backup("startup")
    st = ai.status()
    flag = os.path.join(db.DATA_DIR, ".ai_prompted")
    if FROZEN and not st.get("ok") and not os.path.exists(flag) and sys.stdin and sys.stdin.isatty():
        # One-file install: offer to set up the AI right here, once.
        os.makedirs(db.DATA_DIR, exist_ok=True)
        open(flag, "w").close()
        print("\nThe AI helper (summaries and questions about the research) is not installed yet.")
        print("It runs only on this computer, needs internet once, and downloads a few GB.")
        if input("Install it now? Type Y and press Enter (or just press Enter to skip): ").strip().lower() in ("y", "yes"):
            ai_setup()
            st = ai.status()
        else:
            print("Skipped. Run  CCJE-Research-Platform.exe ai-setup  any time, or double-click Install-AI.bat.")
    print("AI: ready (" + st["model"] + ")" if st.get("ok") else
          "AI: not set up yet (optional). To enable: double-click Install-AI.bat" if FROZEN else
          "AI: not set up yet (optional). To enable, run  python run.py ai-setup")
    wanted = a.port
    a.port = free_port(a.host, a.port)
    if a.port != wanted:
        print(f"(Port {wanted} is already in use by another program, so using {a.port} instead.)")
    from app.server import app, SETUP_CODE
    from waitress import serve
    shown = "localhost" if a.host in ("127.0.0.1", "0.0.0.0") else a.host
    url = f"http://{shown}:{a.port}"
    print(f"\nCCJE Research Platform is running at {url}")
    print(f"Records are saved in: {db.DATA_DIR}")
    if a.host == "0.0.0.0":
        print("Other computers on the same network can open:")
        for ip in lan_ips():
            print(f"    http://{ip}:{a.port}")
        print("If Windows asks to allow access, choose Private networks. Passwords are not encrypted on the network")
        print("unless you add HTTPS (see DEBIAN.md).")
    if cli.user_count() == 0:
        print("First time: the page will ask you to create the first account (the administrator).")
        print(f"Setup code (only needed if you open it from another computer): {SETUP_CODE}")
    print("Leave this window open. Press Ctrl+C to stop.\n")
    if not a.no_browser and a.host == "127.0.0.1" and (os.name == "nt" or sys.platform == "darwin" or os.environ.get("DISPLAY")):
        threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True).start()
    # send_bytes=1 so AI answers stream word by word instead of arriving all at once
    # Only a proxy on this same computer (Caddy) may tell us the visitor's real address. Anyone else's
    # X-Forwarded-* headers are thrown away, so nobody can pretend to be "this computer".
    serve(app, host=a.host, port=a.port, threads=8, send_bytes=1, ident=None,
          trusted_proxy="127.0.0.1", trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
          clear_untrusted_proxy_headers=True)


def main():
    ap = argparse.ArgumentParser(add_help=True, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    for p in [ap, sub.add_parser("start")]:
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--port", type=int, default=5000)
        p.add_argument("--no-browser", action="store_true")
        p.add_argument("--network", action="store_true", help="let other computers on the network open it")
        p.add_argument("--secure-cookies", action="store_true", help="use when served over HTTPS")
    u = sub.add_parser("user"); u.add_argument("name", nargs="?"); u.add_argument("--admin", action="store_true")
    i = sub.add_parser("import"); i.add_argument("file"); i.add_argument("--replace", action="store_true")
    m = sub.add_parser("ai-setup"); m.add_argument("model", nargs="?", default=None)
    a = ap.parse_args()
    ensure_env()
    if a.cmd == "user":
        make_user(a.name, a.admin)
    elif a.cmd == "import":
        do_import(a.file, a.replace)
    elif a.cmd == "ai-setup":
        code = ai_setup(a.model)
        _pause()
        sys.exit(code)
    else:
        start(a)


def _pause():
    if FROZEN and os.name == "nt":
        try:
            input("\nPress Enter to close this window.")
        except EOFError:
            pass


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
    except (RuntimeError, FileNotFoundError) as e:
        print(f"Error: {e}")
        _pause()
        sys.exit(1)
    except SystemExit as e:
        if e.code not in (None, 0):
            print(e.code if isinstance(e.code, str) else "")
            _pause()
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        _pause()
        sys.exit(1)
