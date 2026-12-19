#!/bin/sh
# Start Datalib on macOS or Linux: ./start.sh   (options: ./start.sh --help)
cd "$(dirname "$0")" || exit 1
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    exec "$candidate" start.py "$@"
  fi
done
echo "[datalib] Python 3.10 oder neuer wird benoetigt: https://www.python.org/downloads/" >&2
exit 1
