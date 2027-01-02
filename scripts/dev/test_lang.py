#!/usr/bin/env python3
"""Every text the pages and their scripts use (lang['key'], lang.key, tr('key', 'English')) must be in all the language files."""
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / 'webpanel'
used, defaults = {}, set()
for f in [*(APP / 'public' / 'assets' / 'js').glob('*.js'), *(APP / 'App').rglob('*.html'), *(APP / 'App').rglob('*.php'), *(APP / 'Lib').rglob('*.php')]:
    if f.parent.name == 'Lang':
        continue
    text = f.read_text(encoding='utf-8')
    defaults.update(re.findall(r"""\blang\[['"](\w+)['"]\]\s*(?:\|\s*default|\?\?)""", text))
    # tr('key', 'English'), and lists of texts such as ['zoom-in', 'zoom_in', 'Zoom in']
    for k in re.findall(r"""\b(?:tr|T|label)\((?:[^()'"]*(?:\([^()]*\))?, *)?['"]([a-z]\w*)['"]\s*,\s*['"]""", text) + re.findall(r"""\['[a-z-]+', '([a-z_]+)', '[A-Z]""", text):
        if k != 'key':
            used.setdefault(k, f.relative_to(APP))
            defaults.add(k)
    for k in re.findall(r"""\$?\blang\[['"](\w+)['"]\]|\blang\.(\w+)\b""", text):
        used.setdefault(k[0] or k[1], f.relative_to(APP))
bad = 0
for lang in sorted((APP / 'App' / 'Lang').glob('*.php')):
    names = re.findall(r'''^\s*["'](\w+)["']\s*=>''', lang.read_text(encoding='utf-8'), re.M)
    have = set(names)
    for k in sorted({k for k in names if names.count(k) > 1}):      # PHP would keep the last one only
        print('%s: "%s" is there twice' % (lang.name, k))
        bad += 1
    if lang.name == 'en.php':       # English may be in the page itself: lang['key']|default('...')
        have |= defaults
    for k in sorted(set(used) - have):
        print('%s: "%s" is missing (used in %s)' % (lang.name, k, used[k]))
        bad += 1
print('%d texts used, %d missing' % (len(used), bad))
sys.exit(1 if bad else 0)
