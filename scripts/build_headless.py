"""Run build.FCMacro inside the FreeCAD GUI binary and exit with its status.
Started by `mise run build` (under xvfb-run) or `mise run gui` (--keep-open: the window stays up).
The GUI binary does not forward stdout, so the report and any traceback go to out/build.log; the task prints it."""

import contextlib
import os
import sys
import traceback
from pathlib import Path

from PySide import QtCore

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / os.environ.get('BUILD_MACRO', 'build.FCMacro')
LOG = ROOT / 'out' / 'build.log'
KEEP_OPEN = '--keep-open' in sys.argv


def run():
    status = 0
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('w', buffering=1) as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        try:
            exec(MACRO.read_text(), {'__file__': str(MACRO), '__name__': '__main__'})  # noqa: S102 - selected local build macro
        except Exception:  # noqa: BLE001 - report any build failure and return a nonzero process status
            traceback.print_exc()
            status = 1
    if not KEEP_OPEN:
        # Hard exit: a normal close opens the 'save changes?' dialog and blocks forever under xvfb.
        os._exit(status)


# The main window must be up before the build: wait for the event loop to start.
QtCore.QTimer.singleShot(0, run)
