"""Count triangles in OBJ/3MF files: uv run scripts/count_obj_triangles.py out/*/*  (or run it with FreeCAD: mise run triangles)"""

import os
import re
import sys
import zipfile
from glob import glob


def count_3mf(path: str) -> int:
    with zipfile.ZipFile(path) as z:
        return sum(
            len(re.findall(rb"<(?:\w+:)?triangle[\s/]", z.read(n))) for n in z.namelist() if n.endswith(".model")
        )


def count(path: str) -> int:
    if path.endswith(".3mf"):
        return count_3mf(path)
    total = 0
    with open(path) as f:
        for line in f:
            if line.startswith("f "):
                total += max(len(line.split()) - 3, 0)  # n-gon fan = n-2 triangles
    return total


# FreeCAD runs this file with a different __name__ and its own argv, so run unguarded and keep only model paths.
paths = [a for a in sys.argv[1:] if a.lower().endswith(('.obj', '.3mf'))]
paths = paths or sorted(glob('out/**/*.obj', recursive=True) + glob('out/**/*.3mf', recursive=True))
if not paths:
    print('no .obj/.3mf files found')
else:
    for p in paths:
        print(f'{p}: {count(p)}')
    if len(paths) > 1:
        print(f'total: {sum(count(p) for p in paths)}')
sys.stdout.flush()
os._exit(0)  # FreeCAD's GUI binary stays open otherwise
