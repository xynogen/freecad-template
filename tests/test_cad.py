"""Geometry self-checks for helper.pattern and the sketch helpers. Run inside FreeCAD: `mise run test-cad`."""

import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import FreeCAD as App

from helper import partdesign as pd
from helper import pattern
from helper.dims import Direction, Vec3
from helper.geom import box

VOL = 1e-3


def fused(shapes):
    first, *rest = shapes
    return first.fuse(rest) if rest else first


def check_patterns():
    cube = box(0, 2, 0, 2, 0, 2)
    assert abs(fused(pattern.linear(cube, Vec3(5, 0, 0), 3)).Volume - 24) < VOL, 'linear: 3 separate cubes'
    assert len(fused(pattern.linear(cube, Vec3(5, 0, 0), 3)).Solids) == 3, 'linear: copies stay apart'
    assert len(fused(pattern.grid(cube, 3, 2, 5, 5)).Solids) == 6, 'grid: 3x2 copies'
    ring = pattern.polar(box(10, 12, -1, 1, 0, 2), Direction.Z_POS, 4)
    assert len(fused(ring).Solids) == 4, 'polar: 4 copies'
    assert abs(ring[1].BoundBox.YMax - 12) < VOL, 'polar: 2nd copy rotated 90 degrees about Z'
    flipped = pattern.mirrored(box(1, 3, 0, 2, 0, 2), Vec3(0, 0, 0), Direction.X_POS)
    assert abs(flipped.BoundBox.XMin + 3) < VOL and abs(flipped.BoundBox.XMax + 1) < VOL, 'mirrored: across x=0'
    holes = pattern.holes_at([Vec3(0, 0, 0), Vec3(10, 0, 0)], 1, 5, Direction.Z_POS)
    assert len(holes) == 2 and abs(holes[0].BoundBox.ZMax - 5) < VOL, 'holes_at: along direction'
    for bad in (lambda: pattern.linear(cube, Vec3(1, 0, 0), 0), lambda: pattern.grid(cube, 0, 1, 1, 1)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError('pattern must reject a zero count')


def pad_volume(draw, height=3.0):
    doc = App.newDocument('SketchCheck')
    owner = pd.body(doc, 'Body', 'Body')
    sk = pd.sketch(owner, 'Sk', 0)
    draw(sk)
    doc.recompute()
    pd.check_constrained(sk)
    volume = pd.feature(owner, sk, 'Pad', 'Pad', height).Shape.Volume
    App.closeDocument(doc.Name)
    return volume


def check_sketches():
    expected = 3 * (20 * 10 - (4 - 3.14159265) * 2 * 2)
    assert abs(pad_volume(lambda sk: pd.rounded_rect(sk, 0, 0, 20, 10, 2)) - expected) < 0.01, 'rounded_rect area'
    expected = 3 * (10 * 4 + 3.14159265 * 2 * 2)
    assert abs(pad_volume(lambda sk: pd.slot(sk, 0, 10, 0, 2)) - expected) < 0.01, 'slot area'
    triangle = [(0, 0), (10, 0), (0, 6)]
    assert abs(pad_volume(lambda sk: pd.polygon(sk, triangle)) - 3 * 30) < VOL, 'polygon area'
    try:
        pd.rounded_rect(None, 0, 0, 4, 4, 2)  # ty: ignore[invalid-argument-type]
    except ValueError:
        return
    raise AssertionError('rounded_rect must reject a radius of half the side')


status = 0
try:
    check_patterns()
    check_sketches()
    print('PASS: pattern and sketch helpers')
except Exception:  # noqa: BLE001 - report and return a nonzero status
    traceback.print_exc()
    status = 1
sys.stdout.flush()
os._exit(status)
