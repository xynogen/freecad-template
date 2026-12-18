"""Print each part's overhang area from out/report.json with plain Python: `mise run overhang`."""

import json
import sys
from pathlib import Path

REPORT = Path('out/report.json')

if __name__ == '__main__':
    if not REPORT.exists():
        sys.exit(f'{REPORT} not found; run `mise run build` first')
    report = json.loads(REPORT.read_text())
    print(f'max_overhang_deg: {report["max_overhang_deg"]}')
    for part in report['parts']:
        area = part['overhang_mm2']
        print(f'{part["name"]}: {"no 3MF (preview build)" if area is None else f"{area} mm2"}')
