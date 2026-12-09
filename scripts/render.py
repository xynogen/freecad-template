"""Build, then save PNG renders of the assembly to out/render/. Run via `mise run render` (FreeCAD GUI under xvfb).
Colours come from the build's output layer. The build report and any traceback go to out/build.log; the task prints it."""

import contextlib
import os
import shutil
import traceback
from pathlib import Path

import FreeCADGui as Gui
from PySide import QtCore

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / 'build.FCMacro'
OUT = ROOT / 'out' / 'render'
LOG = ROOT / 'out' / 'build.log'
VIEWS = {'iso': 'viewIsometric', 'top': 'viewTop', 'front': 'viewFront', 'right': 'viewRight'}


def render() -> None:
    exec(MACRO.read_text(), {'__file__': str(MACRO), '__name__': '__main__'})  # noqa: S102 - local build macro
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    view = Gui.getDocument('Assembly').ActiveView
    view.setAxisCross(False)
    view.getViewer().setEnabledNaviCube(False)
    for name, command in VIEWS.items():
        getattr(view, command)()
        view.fitAll()
        view.saveImage(str(OUT / f'{name}.png'), 1600, 1000, 'White')
        print(f'wrote out/render/{name}.png')


def run():
    status = 0
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('w') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        try:
            render()
        except Exception:  # noqa: BLE001 - report and return a nonzero status
            traceback.print_exc()
            status = 1
    os._exit(status)


QtCore.QTimer.singleShot(0, run)
