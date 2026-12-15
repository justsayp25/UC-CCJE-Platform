#!/bin/bash
# Mac: double-click this file. (First time only: right-click > Open, then click Open.)
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Install it from https://www.python.org/downloads/ then double-click this again."
  read -n 1 -s -r -p "Press any key to close."; exit 1
fi
python3 run.py "$@"
echo
read -n 1 -s -r -p "Press any key to close."
