"""Count triangles in 3MF/OBJ files with plain Python: `mise run triangles`, or `python3 scripts/count_triangles.py [files]`.
With no files, counts every .3mf and .obj under out/."""

import re
import sys
import zipfile
from glob import glob


def count_3mf(path: str) -> int:
    with zipfile.ZipFile(path) as z:
        return sum(
            len(re.findall(rb'<(?:\w+:)?triangle[\s/]', z.read(n))) for n in z.namelist() if n.endswith('.model')
        )


def count(path: str) -> int:
    if path.endswith('.3mf'):
        return count_3mf(path)
    total = 0
    with open(path) as f:
        for line in f:
            if line.startswith('f '):
                total += max(len(line.split()) - 3, 0)  # n-gon fan = n-2 triangles
    return total


if __name__ == '__main__':
    paths = sys.argv[1:] or sorted(glob('out/**/*.obj', recursive=True) + glob('out/**/*.3mf', recursive=True))
    if not paths:
        sys.exit('no .obj/.3mf files found; run `mise run build` first')
    for p in paths:
        print(f'{p}: {count(p)}')
    if len(paths) > 1:
        print(f'total: {sum(count(p) for p in paths)}')
