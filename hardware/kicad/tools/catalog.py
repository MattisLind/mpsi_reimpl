#!/usr/bin/env python3
"""Read exact-part JLCPCB evidence from cached public product pages."""
import datetime
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo


def objects(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from objects(item)
    elif isinstance(value, list):
        for item in value:
            yield from objects(item)


def observe(path):
    path = Path(path)
    code = path.stem
    raw = path.read_text()
    payload = ''.join(json.loads(m.group(1)) for m in re.finditer(
        r'self\.__next_f\.push\(\[1,("(?:\\.|[^"\\])*")\]\)', raw))
    found = []
    for line in payload.splitlines():
        match = re.match(r'^[0-9a-f]+:(.*)$', line)
        if match:
            try:
                found.extend(objects(json.loads(match.group(1))))
            except json.JSONDecodeError:
                pass
    matched = [item for item in found if item.get('componentCode') == code]
    info = next((p for p in matched if 'componentLibraryType' in p), {})
    stock = next((p for p in matched if 'overseasStockCount' in p), {})
    return {
        'url': 'https://jlcpcb.com/partdetail/' + code,
        'checked_date': datetime.datetime.fromtimestamp(
            path.stat().st_mtime, ZoneInfo('Europe/Oslo')).date().isoformat(),
        'retrieved_utc': datetime.datetime.fromtimestamp(
            path.stat().st_mtime, datetime.timezone.utc).isoformat(),
        'sha256': hashlib.sha256(raw.encode()).hexdigest(),
        'mpn': info.get('componentModelEn'),
        'manufacturer': info.get('componentBrandEn'),
        'package': info.get('componentSpecificationEn'),
        'category': {'base': 'Basic', 'expand': 'Extended'}.get(
            info.get('componentLibraryType'), 'Unverified'),
        'stock': stock.get('overseasStockCount'),
        'datasheet': info.get('dataManualUrl'),
    }


if __name__ == '__main__':
    import sys
    for file in sorted(Path(sys.argv[1]).glob('C*.html')):
        data = observe(file)
        print(file.stem, data['mpn'], data['package'], data['category'], data['stock'])
