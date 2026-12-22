#!/usr/bin/env python3
"""The week's Meteor passes in one Discord message (v1.6.0, scripts/weekly_summary.sh).

    weekly_summary.py DB IMAGE_OUTPUT [DAYS] [SITE_URL] [TITLE]

Prints the message, then the best pass's picture on a line of its own (none when there is no
decoded pass). Passes are the scheduled Meteor passes that have ended in the last DAYS days (7);
"with pictures" counts decoded_passes rows with images, the average quality is over those, and the
best one is the highest quality (then elevation). The picture is the full-size image the pass's
card thumbnail was made from (same contents as -website-thumbnail.jpg), else that thumbnail.
"""
import hashlib
import os
import sqlite3
import sys
import time
from datetime import datetime


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def card_picture(images, rel):
    card = os.path.join(images, 'thumb', rel + '-website-thumbnail.jpg')
    if not os.path.isfile(card):
        return None
    folder, base = os.path.split(os.path.join(images, 'thumb', rel))
    size, sum_ = os.path.getsize(card), None
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return card
    for n in names:
        p = os.path.join(folder, n)
        if not (n.startswith(base + '-') and n.endswith('.jpg')) or p == card or os.path.getsize(p) != size:
            continue
        sum_ = sum_ or md5(card)
        if md5(p) == sum_:
            full = os.path.join(images, rel + n[len(base):])
            if os.path.isfile(full):
                return full
    return card


def main(argv):
    if len(argv) < 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    db, images = argv[1], argv[2]
    days = int(argv[3]) if len(argv) > 3 and argv[3] else 7
    site = (argv[4] if len(argv) > 4 else '').rstrip('/')
    title = argv[5] if len(argv) > 5 and argv[5] else 'Raspberry-SatWX'
    now = int(time.time())
    since = now - days * 86400
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    cols = {r[1] for r in con.execute('PRAGMA table_info(decoded_passes)')}
    q = 'quality' if 'quality' in cols else 'NULL'
    dec = 'IFNULL(d.decoded, 1)' if 'decoded' in cols else '1'
    scheduled = con.execute("SELECT count() FROM predict_passes WHERE sat_name LIKE 'METEOR%' "
                            "AND pass_end BETWEEN ? AND ?", (since, now)).fetchone()[0]
    rows = con.execute(f"SELECT d.id, d.pass_start, d.file_path, {q}, d.daylight_pass, p.sat_name, p.max_elev "
                       "FROM decoded_passes d LEFT JOIN predict_passes p ON p.pass_start = d.pass_start "
                       f"WHERE d.sat_type < 2 AND {dec} = 1 AND d.img_count > 0 AND d.pass_start >= ?",
                       (since,)).fetchall()
    con.close()
    made = len(rows)
    quals = [r[3] for r in rows if r[3] is not None]
    lines = [f'**{title}: the last {days} days**']
    if not scheduled and not made:
        lines.append('No Meteor passes.')
        print('\n'.join(lines))
        return 0
    share = f' ({round(100 * made / scheduled)} %)' if scheduled else ''
    lines.append(f'Meteor passes: {scheduled}, with pictures: {made}{share}')
    if quals:
        lines.append(f'Average quality: {round(sum(quals) / len(quals))} %')
    best = None
    if rows:
        best = max(rows, key=lambda r: (r[3] if r[3] is not None else -1, r[6] or 0))
        when = datetime.fromtimestamp(best[1]).strftime('%a %d/%m %H:%M')
        sat = (best[5] or 'METEOR').replace('METEOR-', '')
        bits = [f'Best: {sat} {when}']
        if best[3] is not None:
            bits.append(f'quality {best[3]} %')
        if best[6]:
            bits.append(f'{best[6]}°')
        bits.append('day' if best[4] == 1 else 'night')
        lines.append(', '.join(bits))
        if site:
            lines.append(f'<{site}/captures/listImages?pass_id={best[0]}> · best of the weeks: <{site}/best>')
    print('\n'.join(lines))
    if best:
        pic = card_picture(images, best[2])
        if pic:
            print(pic)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
