"""Build, then save PNG renders of the assembly to out/render/. Run via `mise run render` (FreeCAD GUI under xvfb)."""

import os
import shutil
import sys
import traceback
from pathlib import Path

import FreeCADGui as Gui
from PySide import QtCore

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / 'build.FCMacro'
OUT = ROOT / 'out' / 'render'
VIEWS = {'iso': 'viewIsometric', 'top': 'viewTop', 'front': 'viewFront', 'right': 'viewRight'}


def run():
    status = 0
    try:
        exec(MACRO.read_text(), {'__file__': str(MACRO), '__name__': '__main__'})  # noqa: S102 - local build macro
        import pipeline

        doc = Gui.getDocument('Assembly')
        colors = {name: cls.color.as_tuple() for name, cls in pipeline.discover().items()}
        for obj in doc.Document.Objects:
            if obj.Name in colors:
                doc.getObject(obj.Name).ShapeColor = colors[obj.Name]
        shutil.rmtree(OUT, ignore_errors=True)
        OUT.mkdir(parents=True)
        view = doc.ActiveView
        view.setAxisCross(False)
        view.getViewer().setEnabledNaviCube(False)
        for name, command in VIEWS.items():
            getattr(view, command)()
            view.fitAll()
            view.saveImage(str(OUT / f'{name}.png'), 1600, 1000, 'White')
    except Exception:  # noqa: BLE001 - report and return a nonzero status
        traceback.print_exc()
        status = 1
    sys.stdout.flush()
    os._exit(status)


QtCore.QTimer.singleShot(0, run)
