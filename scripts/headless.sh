#!/usr/bin/env bash
# Run a FreeCAD script under xvfb and print the log it writes: the GUI binary does not forward stdout.
# Usage: scripts/headless.sh <script> <log>. FREECAD_TIMEOUT (seconds, default 600) stops a hung dialog.
set -u
script=$1 log=$2
limit=${FREECAD_TIMEOUT:-600}
rm -f "$log"
# shellcheck disable=SC2086 # $FREECAD may be a command with arguments (the Flatpak default).
timeout -k 10 "$limit" xvfb-run -a -s "-screen 0 1654x931x24" $FREECAD "$PWD/$script" >/dev/null 2>&1
status=$?
if [ -s "$log" ]; then
  cat "$log"
else
  echo "FreeCAD wrote no $log (crash or startup failure; run \$FREECAD $script to see its output)"
fi
if [ "$status" -eq 124 ]; then
  echo "FreeCAD timed out after $limit s (FREECAD_TIMEOUT)"
fi
exit "$status"
