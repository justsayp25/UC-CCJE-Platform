"""Builds the single-file program (CCJE-Research-Platform.exe on Windows). Run by build-exe.bat."""
import glob
import os
import sys

import PyInstaller.__main__ as pyi

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
SEP = ";" if os.name == "nt" else ":"
args = ["run.py", "--onefile", "--noconfirm", "--clean", "--name", "CCJE-Research-Platform",
        "--icon", os.path.join("app", "static", "app.ico"),
        "--add-data", f"app{os.sep}static{SEP}app{os.sep}static",
        "--collect-submodules", "waitress", "--collect-submodules", "app",
        "--collect-data", "reportlab", "--hidden-import", "openpyxl", "--hidden-import", "PIL"]
sheets = [f for f in glob.glob("*.xlsx") if not f.startswith("~$")]
if sheets:
    args += ["--add-data", f"{sheets[0]}{SEP}seed"]
    print("Including spreadsheet:", sheets[0])
else:
    print("No .xlsx found next to build_exe.py, so the program will start empty.")
pyi.run(args)
print("\nDone:", os.path.join(HERE, "dist", "CCJE-Research-Platform" + (".exe" if os.name == "nt" else "")))
