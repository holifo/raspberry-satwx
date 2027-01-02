#!/usr/bin/env python3
"""Quick tests of the parts that broke before (v1.6.0; run by scripts/dev/check_syntax.sh).

    python3 scripts/dev/unit_tests.py      prints the failures; exit 1 if there are any

- every call of rtlsdr_list.py (shell lines, Python subprocess lists, Python calls of its functions)
  gives a number of arguments the script accepts (v1.3.1: band_scan's roles() passed one too many,
  rtlsdr_list.py printed nothing and Reception said "No RTL-SDR found")
- every setting in the schema has a line in settings_form.py's FORM, and FORM/WHEN/CHOICES name only
  real settings
- the changelog parser (webpanel/Lib/Changelog.php) finds this repo's releases (v1.3.2: it looked
  for the wrong heading and About > Changes was empty)
- rtlsdr_list.py's meteor check with fake dongles (v1.6.0)
- spectrogram.py's interference finder on a made-up waterfall (v1.6.0)
- Diagnose::pass on a few made-up passes (v1.6.0), when php is there
- Models\\Stats::expect on a made-up history (v1.10.0): the average, untried and daylight-only
  passes left out, too few passes give nothing
- the hand-over of the Meteor dongle from Raspberry-AeroLink (v1.8.0): shared_free_dongle ends its
  dumpvdl2 before a pass, and scans and self-tests ask for the dongle and wait for it
"""
import ast
import inspect
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TOOLS = os.path.join(ROOT, 'scripts', 'tools')
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'image_processors'))

FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL', what)


def files(*exts):
    out = subprocess.run(['git', 'ls-files'] + [f'*{e}' for e in exts], cwd=ROOT,
                         capture_output=True, text=True).stdout.split()
    return [f for f in out if f.startswith(('scripts/', 'install_and_upgrade.sh', 'ansible/'))]


# ---- rtlsdr_list.py: what each command accepts (the length of sys.argv after the script name)
def rtlsdr_arities():
    src = open(os.path.join(TOOLS, 'rtlsdr_list.py')).read()
    found = {}
    for cmd, cond in re.findall(r"sys\.argv\[1\] == '(\w+)' and len\(sys\.argv\) (== \d+|in \([\d, ]+\))", src):
        nums = [int(n) for n in re.findall(r'\d+', cond)]
        found[cmd] = {n - 1 for n in nums}        # without the script name: command + its arguments
    return found


def shell_words(text):
    """Words of a shell command up to the first unquoted ) | ; < > & at the top level, keeping
    "$(…)" and "${…}" (with their own quotes inside) as parts of one word."""
    words, cur, i, quote, depth, have = [], '', 0, None, 0, False
    while i < len(text):
        c = text[i]
        if depth == 0 and quote is None and c in ' \t\n':
            if have:
                words.append(cur)
            cur, have = '', False
            i += 1
            continue
        if depth == 0 and quote is None and c in ')|;<>&':
            break
        if depth == 0 and quote is None and c == '2' and text[i:i + 2] == '2>':
            break
        have = True
        if quote is None and depth == 0 and c in '"\'':
            quote = c
        elif quote == c and depth == 0:
            quote = None
        elif quote != "'" and text.startswith('$(', i):
            depth += 1
            cur += '$('
            i += 2
            continue
        elif quote != "'" and depth and c == ')':
            depth -= 1
        cur += c
        i += 1
    if have:
        words.append(cur)
    return words


def test_rtlsdr_callers():
    ar = rtlsdr_arities()
    check({'pick', 'meteor', 'serial', 'geo', 'hrpt', 'gain', 'roles', 'claims', 'holders'} <= set(ar),
          f'rtlsdr_list.py commands not all found by the test: {sorted(ar)}')
    n = 0
    for f in files('.sh'):
        lines = open(os.path.join(ROOT, f)).read().replace('\\\n', ' ').split('\n')
        for no, line in enumerate(lines, 1):
            if line.lstrip().startswith('#'):
                continue
            for m in re.finditer(r'rtlsdr_list\.py"?\s', line):
                words = shell_words(line[m.end():])
                if not words or words[0] not in ar:
                    continue
                n += 1
                check(len(words) in ar[words[0]],
                      f'{f}: rtlsdr_list.py {words[0]} with {len(words) - 1} arguments (accepts {sorted(a - 1 for a in ar[words[0]])}): {line.strip()[:120]}')
    import rtlsdr_list
    for f in files('.py'):
        if f.endswith('rtlsdr_list.py') or f.startswith('scripts/dev/'):
            continue
        tree = ast.parse(open(os.path.join(ROOT, f)).read())
        for node in ast.walk(tree):
            if isinstance(node, ast.List) and any(isinstance(e, ast.Constant) and e.value == 'rtlsdr_list.py'
                                                  for e in ast.walk(node)):
                # [python, path(…'rtlsdr_list.py'), 'cmd', args…]
                at = next(i for i, e in enumerate(node.elts) if 'rtlsdr_list.py' in ast.dump(e))
                rest = node.elts[at + 1:]
                if rest and isinstance(rest[0], ast.Constant) and rest[0].value in ar:
                    n += 1
                    check(len(rest) in ar[rest[0].value],
                          f'{f}:{node.lineno}: rtlsdr_list.py {rest[0].value} with {len(rest) - 1} arguments')
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == 'rtlsdr_list'):
                fn = getattr(rtlsdr_list, node.func.attr, None)
                check(fn is not None, f'{f}:{node.lineno}: rtlsdr_list.{node.func.attr} does not exist')
                if fn:
                    n += 1
                    try:
                        inspect.signature(fn).bind(*[None] * len(node.args),
                                                   **{k.arg: None for k in node.keywords})
                    except TypeError as e:
                        check(False, f'{f}:{node.lineno}: rtlsdr_list.{node.func.attr}(): {e}')
    check(n >= 10, f'only {n} rtlsdr_list.py calls found (the test lost track of them)')
    return n


def test_meteor_check():
    import rtlsdr_list as R
    one = [(0, 'RTLSDRBlog', 'Blog V4', '00000777')]
    two = one + [(1, 'Nooelec', 'NESDR', '00000001')]
    devs = lambda rows: [{'index': i, 'maker': m, 'model': mo, 'serial': s} for i, m, mo, s in rows]
    try:
        d1, d2 = devs(one), devs(two)
        R.meteor_check('1', True, '', d1)
    except Exception:                       # devices() returns another shape: build it the script's way
        os.environ['SW1_FAKE_RTLSDR'] = 'RTLSDRBlog|Blog V4|00000777'
        d1 = R.devices()
        os.environ['SW1_FAKE_RTLSDR'] = 'RTLSDRBlog|Blog V4|00000777;Nooelec|NESDR|00000001'
        d2 = R.devices()
    check(R.meteor_check('1', True, '', d1)[1] == 'fallback', 'meteor_check: one other dongle is not the fallback')
    check(R.meteor_check('777', True, '', d1)[1] == 'ok', 'meteor_check: serial 777 not found')
    check(R.meteor_check('1', True, '', [])[1] == 'none', 'meteor_check: no dongle is not none')
    check(R.meteor_check('1', True, '00000001', d2)[1] == 'fallback',
          "meteor_check: Raspberry-Downlink's dongle taken for the Meteors")


def test_form_coverage():
    import settings_form as F
    schema = json.load(open(os.path.join(ROOT, 'config', 'settings_schema.json')))
    props = set(schema['properties'])
    in_form = {row[0] for _, rows in F.FORM for row in rows} | set(getattr(F, 'PAIRS', {}).values())
    for p in sorted(props - in_form):
        check(False, f'setting {p} has no line in settings_form.py FORM')
    for p in sorted(in_form - props):
        check(False, f'settings_form.py FORM names {p}, which is not in the schema')
    for name in ('WHEN', 'CHOICES', 'PAIRS'):
        for k, v in (getattr(F, name, {}) or {}).items():
            if name == 'PAIRS':
                check(v in props, f'settings_form.py PAIRS: {k} has no {v} in the schema')
            check(k in props, f'settings_form.py {name} names {k}, which is not in the schema')
            if name == 'WHEN':
                check(v[0] in props, f'settings_form.py WHEN: {k} depends on {v[0]}, which is not in the schema')


def test_changelog():
    php = shutil.which('php')
    if not php:
        return
    code = ("require 'webpanel/Lib/Changelog.php'; $r = \\Lib\\Changelog::releases('https://example.org');"
            "echo json_encode(array_map(function ($x) { return $x['version'] ?? ($x['v'] ?? ''); }, $r ?: []));")
    tmp = os.path.join(ROOT, 'webpanel', 'CHANGELOG.md')
    made = not os.path.exists(tmp)
    if made:
        shutil.copy(os.path.join(ROOT, 'CHANGELOG.md'), tmp)
    try:
        out = subprocess.run([php, '-r', code], cwd=ROOT, capture_output=True, text=True, timeout=30)
    finally:
        if made:
            os.remove(tmp)
    try:
        rel = json.loads(out.stdout or '[]')
    except ValueError:
        rel = []
    version = open(os.path.join(ROOT, 'VERSION')).read().strip()
    check(len(rel) >= 3, f'Changelog::releases found {len(rel)} releases in CHANGELOG.md ({out.stderr.strip()[:200]})')
    check(not rel or version in json.dumps(rel), f'Changelog::releases does not list VERSION {version}')


def test_spurs():
    try:
        import numpy as np
        import spectrogram as S
    except Exception as e:                  # numpy/matplotlib missing: the Pi has them, CI may not
        print(f'skip find_spurs ({e})')
        return
    rng = np.random.default_rng(1)
    rows, n, fs, f0 = 300, 4096, 1.024e6, 137.9
    fft = rng.normal(-60, 1.5, (rows, n))
    hz = (np.arange(n) - n // 2) * fs / n
    for off in (-30e3, 200e3):              # steady lines
        fft[:, np.argmin(abs(hz - off))] += 18
    fft[: rows // 3, np.argmin(abs(hz + 300e3))] += 18     # a third of the time only: not steady
    fft[:, n // 2] += 25                    # DC spike
    sig = abs(hz) < 55e3
    fft[100:200, sig] += 8                  # the LRPT signal itself
    found = S.find_spurs(fft, fs, f0)
    mhz = sorted(round(s[0], 3) for s in found)
    check(round(f0 - 0.03, 3) in mhz and round(f0 + 0.2, 3) in mhz, f'find_spurs missed a steady line: {mhz}')
    check(round(f0 - 0.3, 3) not in mhz, f'find_spurs took a part-time line: {mhz}')
    check(round(f0, 3) not in mhz, f'find_spurs took the DC spike: {mhz}')
    inside = [s for s in found if round(s[0], 3) == round(f0 - 0.03, 3)]
    check(inside and inside[0][3], 'find_spurs: the line 30 kHz off is not marked inside the signal')


def test_satellite_carrier():
    """spectrogram.py satellite_carrier: a bare carrier that slides with the Doppler shift, not the DC
    spike, a steady line or a healthy LRPT signal."""
    try:
        import numpy as np
    except ImportError:
        return
    import spectrogram as S
    rng = np.random.default_rng(2)
    rows, n, fs = 1600, 4096, 1.024e6
    hz = (np.arange(n) - n // 2) * fs / n
    dop = -3200 * np.tanh(np.linspace(-2, 2, rows))
    base = rng.normal(-80, 1.5, (rows, n)).astype(np.float32)
    base[:, abs(hz) < 50e3] += 8                       # a healthy pass
    base[:, n // 2] += 25
    base[:, np.argmin(abs(hz - 1500))] += 20           # steady line
    check(not S.satellite_carrier(base, fs, dop).any(), 'satellite_carrier: found in a healthy pass')
    bad = base.copy()
    for r in range(600, 760):
        bad[r, np.argmin(abs(hz - dop[r] + 2250))] += 20
    m = S.satellite_carrier(bad, fs, dop)
    check(140 <= m.sum() <= 200 and m[620:740].all() and not m[:560].any(), f'satellite_carrier: 160 rows of carrier gave {m.sum()}')
    check(not S.satellite_carrier(bad, fs, None).any(), 'satellite_carrier without orbits')


def test_fail_reason():
    src = open(os.path.join(ROOT, 'scripts', 'common.sh')).read()
    fn = re.search(r'^pass_fail_reason\(\) \{.*?^\}', src, re.M | re.S).group(0)
    for args, want in (('6.4 0 900 900 "" 860', 'sat_fault'), ('6.4 0 900 900 "" 0', 'no_lock'), ('1 0 900 900', 'no_signal'),
                       ('6.4 0 900 900 "" NULL', 'no_lock'), ('6.4 40 900 900 "" 60', 'too_short'), ('6 0 100 900 "" 860', 'receiver')):
        got = subprocess.run(['bash', '-c', fn + '\npass_fail_reason ' + args], capture_output=True, text=True, timeout=10).stdout.strip()
        check(got == want, f'pass_fail_reason {args}: {got}, expected {want}')


def test_signal_drop():
    """alerts.py signal_drop: six passes against the station's own earlier ones of the same height."""
    sys.path.insert(0, os.path.join(ROOT, 'scripts', 'tools'))
    import alerts
    good = [(e, 5 + e / 5) for e in (20, 30, 40, 50, 60, 70, 25, 35, 45, 55) * 4]
    last = [(e, 5 + e / 5) for e in (22, 48, 61, 33, 41, 57)]
    check(alerts.signal_drop(good + last) is None, 'signal_drop: no change')
    weak = [(e, s - 3) for e, s in last]
    got = alerts.signal_drop(good + weak)
    check(got is not None and 2.5 < got < 3.5, f'signal_drop: 3 dB weaker gave {got}')
    check(alerts.signal_drop(good + [(e, s - (3 if i < 3 else 0)) for i, (e, s) in enumerate(last)]) is None, 'signal_drop: three weak passes only')
    some = [(e, s - 1.5) for e, s in last]
    check(alerts.signal_drop(good + some) is None and alerts.signal_drop(good + some, True) is not None, 'signal_drop: lasts until within 1 dB')
    check(alerts.signal_drop(good[:3] + weak) is None, 'signal_drop: too little to compare with')


def test_raw_list():
    """raw_list.py choose: the newest passes and the newest weak ones."""
    import raw_list
    d = [('a', {'start': 1, 'quality': 10}), ('b', {'start': 2, 'quality': 20, 'carrier_s': 700}), ('c', {'start': 3, 'quality': 90}),
         ('d', {'start': 4, 'quality': None}), ('e', {'start': 5, 'quality': 95}), ('f', {'start': 6, 'quality': 99})]
    check(raw_list.choose(d, 2) == {'f', 'e', 'd', 'a'}, f'raw_list: {raw_list.choose(d, 2)}')
    check(raw_list.choose(d, 0) == set(), 'raw_list: none kept with 0')


def test_raw_clean():
    """raw_clean.py: a steady line inside the signal goes, a signal beside it stays, at a quarter of the rate."""
    try:
        import numpy as np
    except ImportError:
        return
    import contextlib
    import io
    import tempfile
    import raw_clean
    fs, n = 1.024e6, 1 << 22
    t = np.arange(n) / fs
    rng = np.random.default_rng(3)
    x = 8 * (rng.normal(size=n) + 1j * rng.normal(size=n)) + 20 * np.exp(-2j * np.pi * 28100 * t)
    x += 20 * np.exp(2j * np.pi * (9000 * t + 1500 * t * t))             # moves, like a satellite: 9 to 21 kHz
    o = np.empty(2 * n)
    o[0::2], o[1::2] = x.real, x.imag
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, 'a'), os.path.join(d, 'b')
        np.clip(o + 127.5, 0, 255).astype(np.uint8).tofile(a)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            raw_clean.main(a, b, fs)
        y = np.fromfile(b, '<i2').astype(float)
    check(out.getvalue().split() == ['256000', '-28.1'], f'raw_clean: {out.getvalue().strip()}')
    y = y[0::2] + 1j * y[1::2]
    check(abs(len(y) - n / 4) < 9000, f'raw_clean: {len(y)} samples')
    y = y[:1 << 19] if len(y) >= 1 << 19 else y
    s = np.abs(np.fft.fft(y[20000:20000 + (1 << 19)] * np.hanning(len(y[20000:20000 + (1 << 19)])))) ** 2
    f = np.fft.fftfreq(len(s), 4 / fs)
    line, moving = s[np.abs(f + 28100) < 100].sum(), s[(f > 8000) & (f < 22000)].sum()
    check(line < moving / 200, f'raw_clean: the line is still there ({line / moving:.4f})')


def test_diagnose():
    php = shutil.which('php')
    if not php:
        return
    cases = [
        ({'fail_reason': 'no_sdr'}, 'dg_receiver'),
        ({'quality': 90, 'snr_peak': 9, 'max_elev': 60}, 'dg_good'),
        ({'quality': 0, 'snr_peak': 6, 'max_elev': 49, 'carrier_s': 790, 'fail_reason': 'sat_fault'}, 'dg_satfault'),
        ({'quality': 60, 'snr_peak': 11, 'max_elev': 52, 'carrier_s': 60}, 'dg_satfault'),
        ({'quality': 90, 'snr_peak': 11, 'max_elev': 52, 'carrier_s': 60}, 'dg_good'),
        ({'quality': 20, 'snr_peak': 1.5, 'max_elev': 70}, 'dg_antenna'),
        ({'quality': 30, 'snr_peak': 5, 'max_elev': 18}, 'dg_low'),
        ({'quality': 50, 'snr_peak': 5, 'max_elev': 50,
          'spurs': json.dumps([[137.88, 9, 90, True]])}, 'dg_spur'),
    ]
    code = ("require 'webpanel/Lib/Diagnose.php'; $c = json_decode(stream_get_contents(STDIN), true);"
            "echo json_encode(array_map(function ($i) { $d = \\Lib\\Diagnose::pass($i); return $d['key'] ?? null; }, $c));")
    out = subprocess.run([php, '-r', code], cwd=ROOT, input=json.dumps([c for c, _ in cases]),
                         capture_output=True, text=True, timeout=30)
    try:
        got = json.loads(out.stdout)
    except ValueError:
        check(False, f'Diagnose::pass failed: {out.stdout[:200]} {out.stderr[:200]}')
        return
    for (info, want), key in zip(cases, got):
        check(key == want, f'Diagnose::pass({info}) = {key}, expected {want}')


# ---- Raspberry-AeroLink on this project's dongle (v1.8.0)
def test_aerolink_handover():
    import tempfile
    import threading
    import time
    src = open(os.path.join(ROOT, 'scripts', 'common.sh')).read()
    m = re.search(r'^shared_free_dongle\(\) \{.*?^\}', src, re.M | re.S)
    alive = lambda q: q.poll() is None
    with tempfile.TemporaryDirectory() as d:
        os.mkdir(os.path.join(d, 'holds'))

        def free(index):
            return subprocess.run(['bash', '-c', 'SHARED_DIR=$1; log() { echo "$1"; }\n' + m.group(0) + '\nshared_free_dongle "$2"',
                                   '-', d, str(index)], capture_output=True, text=True, timeout=20).stdout

        def hold(name, third):
            q = subprocess.Popen(['bash', '-c', 'exec -a "$1" sleep 60', '-', name])
            time.sleep(0.2)
            with open(os.path.join(d, 'holds', str(q.pid)), 'w') as f:
                f.write('0 777' + third + '\n')
            return q
        q = hold('dumpvdl2', ' aerolink')
        free(1)
        check(alive(q), 'shared_free_dongle 1 leaves the dumpvdl2 on dongle 0')
        said = free(0)
        try:
            q.wait(1)
        except subprocess.TimeoutExpired:
            pass
        check(not alive(q) and 'Raspberry-AeroLink' in said, 'shared_free_dongle 0 ends the dumpvdl2 on dongle 0 and says so')
        q.kill(); q.wait()
        q = hold('/opt/aerolink/bin/acarsdec', ' aerolink')
        said = free(0)
        try:
            q.wait(1)
        except subprocess.TimeoutExpired:
            pass
        check(not alive(q) and 'Raspberry-AeroLink' in said, 'shared_free_dongle 0 ends its acarsdec too')
        q.kill(); q.wait()
        other = hold('something-else', ' aerolink')          # its number was used again by another program
        free(0)
        check(alive(other), 'shared_free_dongle ends nothing but the decoders')
        other.kill(); other.wait()
        for h in os.listdir(os.path.join(d, 'holds')):
            os.remove(os.path.join(d, 'holds', h))
        two = hold('receive_sat', '')
        said = free(0)
        check(alive(two) and 'Raspberry-Downlink' in said, 'a two-field hold is still Raspberry-Downlink\'s')
        two.kill(); two.wait()
        for h in os.listdir(os.path.join(d, 'holds')):
            os.remove(os.path.join(d, 'holds', h))

        # the setting names a dongle that isn't connected (serial 1, with only 777 there): the pass
        # records with 777, so the pass list and the hand-over must say 777 / #0 too
        fns = '\n'.join(re.search(r'^' + n + r'\(\) \{.*?^\}', src, re.M | re.S).group(0)
                        for n in ('meteor_sdr_index', 'downlink_dongle', 'shared_passes'))
        env = dict(os.environ, SATWX_HOME=ROOT, SHARED_DIR=d, USE_DEVICE_STRING='true', METEOR_M2_3_SDR_DEVICE_ID='1',
                   RECEIVER_TYPE='rtlsdr', SW1_FAKE_RTLSDR='RTLSDRBlog|Blog V4|777', SATWX_LOG='/dev/null')
        said = subprocess.run(['bash', '-c', fns + '\nSQLITE3=true; meteor_sdr_index; shared_passes'], env=env,
                              capture_output=True, text=True).stdout.split()
        check(said[:1] == ['0'], f'meteor_sdr_index gives the dongle the pass will use ({said})')
        check(json.load(open(os.path.join(d, 'satwx-passes.json')))['serial'] == '777', 'the pass list names the dongle the passes will use')

        import sharing
        note = os.path.join(d, 'satwx-scan.json')
        with sharing.borrowed(0, 60, d):
            j = json.load(open(note))
            check(str(j['index']) == '0' and j['pid'] == os.getpid() and 0 < j['end'] - time.time() <= 61, 'a scan says which dongle it uses and until when')
        check(not os.path.exists(note), 'a scan that ended takes its note away')
        q = hold('dumpvdl2', ' aerolink')
        h = os.path.join(d, 'holds', str(q.pid))
        threading.Timer(1, lambda: os.remove(h)).start()
        t = time.time()
        with sharing.borrowed(0, 60, d):
            took = time.time() - t
        check(0.8 < took < 3, f'a scan waits until Raspberry-AeroLink has let go ({took:.1f} s)')
        q.kill(); q.wait()


def test_expect():
    php = shutil.which('php')
    if not php:
        return
    code = r'''
    namespace Lib { abstract class Model { protected $db_conn; function __construct($d) { $this->db_conn = $d; } } }
    namespace {
    require 'webpanel/App/Models/Stats.php';
    $db = new SQLite3(':memory:');
    $db->exec("CREATE TABLE predict_passes (sat_name text, pass_start int, pass_end int, max_elev int, is_active int, fail_reason text)");
    $db->exec("CREATE TABLE decoded_passes (id integer primary key, pass_start int, file_path text, quality int, img_count int, decoded int, daylight_pass int, sat_type int, spurs text, carrier_s int)");
    $t = time() - 30 * 86400; $i = 0;
    $add = function ($sat, $elev, $q, $pics, $fail = null, $row = true) use ($db, &$t, &$i) {
      $t += 3600; $i++;
      $db->exec("INSERT INTO predict_passes VALUES ('$sat', $t, " . ($t + 600) . ", $elev, 1, " . ($fail ? "'$fail'" : 'NULL') . ")");
      if ($row) { $db->exec("INSERT INTO decoded_passes (pass_start, file_path, quality, img_count, decoded, sat_type) VALUES ($t, 'p$i', " . ($q === null ? 'NULL' : $q) . ", $pics, " . ($pics ? 1 : 0) . ", 0)"); }
    };
    foreach ([80, 60, 0, 40] as $q) { $add('METEOR-M2 3', 55, $q, $q ? 5 : 0, $q ? null : 'no_lock'); }
    $add('METEOR-M2 3', 55, null, 0, 'daylight_only');      // left out
    $add('METEOR-M2 3', 55, null, 0, null, false);          // never tried: left out
    foreach ([50, 70] as $q) { $add('METEOR-M2 4', 20, $q, 5); }
    $s = new App\Models\Stats($db);
    echo json_encode([$s->expect('METEOR-M2 3', 60), $s->expect('METEOR-M2 4', 20), $s->expect('METEOR-M2 3', 80)]);
    }
    '''
    out = subprocess.run([php, '-r', code.replace('<?php', '')], cwd=ROOT, capture_output=True, text=True, timeout=30)
    try:
        a, b, c = json.loads(out.stdout)
    except ValueError:
        check(False, f'Stats::expect failed: {out.stdout[:200]} {out.stderr[:300]}')
        return
    check(a and a['q'] == 45 and a['n'] == 4 and a['ok'] == 75 and a['from'] == 'sat',
          f'Stats::expect for M2 3 at 60°: {a} (expected the average 45 % of 4 passes, 75 % with pictures)')
    check(b is None, f'Stats::expect with 2 passes gave {b} (expected nothing)')
    check(c is None, f'Stats::expect at an elevation band without passes gave {c}')



def test_zipout():
    """Lib\\ZipOut (v1.11.0): the streamed zip opens cleanly and holds the files unchanged."""
    php = shutil.which('php')
    if not php:
        return
    import tempfile, zipfile, io
    with tempfile.TemporaryDirectory() as d:
        files = {}
        for i, size in enumerate([0, 1, 70000]):
            path = os.path.join(d, f'f{i}.jpg')
            with open(path, 'wb') as f:
                f.write(os.urandom(size))
            files[f'PASS-20261224-101010-pic_{i}.jpg'] = path
        files['missing.jpg'] = os.path.join(d, 'nope.jpg')
        code = ("require 'webpanel/Lib/ZipOut.php'; $f = json_decode(stream_get_contents(STDIN), true);"
                "\\Lib\\ZipOut::send('t.zip', $f);")
        out = subprocess.run([php, '-r', code], cwd=ROOT, input=json.dumps(files).encode(),
                             capture_output=True, timeout=30)
        try:
            z = zipfile.ZipFile(io.BytesIO(out.stdout))
            bad = z.testzip()
            names = sorted(z.namelist())
            same = all(z.read(n) == open(files[n], 'rb').read() for n in names)
        except Exception as e:
            check(False, f'ZipOut: not a zip ({e}; {out.stderr[:200]!r})')
            return
        check(bad is None, f'ZipOut: bad CRC in {bad}')
        check(names == sorted(k for k in files if k != 'missing.jpg'), f'ZipOut: names {names}')
        check(same, 'ZipOut: contents differ')


def test_elevation_advice():
    """Stats::minElevationAdvice (v1.11.0): raise the minimum past the lowest bands that never gave pictures."""
    php = shutil.which('php')
    if not php:
        return
    code = r"""
    namespace Lib { abstract class Model { protected $db_conn; function __construct($d) { $this->db_conn = $d; } } }
    namespace {
    require 'webpanel/App/Models/Stats.php';
    function run($plan, $min) {
      $db = new SQLite3(':memory:');
      $db->exec("CREATE TABLE predict_passes (sat_name text, pass_start int, pass_end int, max_elev int, is_active int, fail_reason text)");
      $db->exec("CREATE TABLE decoded_passes (id integer primary key, pass_start int, file_path text, quality int, img_count int, decoded int, daylight_pass int, sat_type int, spurs text, carrier_s int)");
      $t = time() - 30 * 86400; $i = 0;
      foreach ($plan as list($elev, $count, $pics)) {
        for ($k = 0; $k < $count; $k++) {
          $t += 3600; $i++; $q = $pics ? 70 : 0;
          $db->exec("INSERT INTO predict_passes VALUES ('METEOR-M2 3', $t, " . ($t + 600) . ", $elev, 1, " . ($pics ? 'NULL' : "'no_lock'") . ")");
          $db->exec("INSERT INTO decoded_passes (pass_start, file_path, quality, img_count, decoded, sat_type) VALUES ($t, 'p$i', $q, " . ($pics ? 5 : 0) . ", " . ($pics ? 1 : 0) . ", 0)");
        }
      }
      return (new App\Models\Stats($db))->minElevationAdvice($min);
    }
    echo json_encode([
      run([[20, 8, false], [30, 7, false], [40, 5, true]], 15),   // 15-25 and 25-35 empty: to 35
      run([[20, 8, false], [30, 3, false], [40, 5, true]], 15),   // 25-35 too few passes: to 25
      run([[20, 8, true], [30, 8, false]], 15),                   // the lowest band gives pictures: none
      run([[20, 8, false]], 25),                                  // already above it: none
    ]);
    }
    """
    out = subprocess.run([php, '-r', code], cwd=ROOT, capture_output=True, text=True, timeout=30)
    try:
        a, b, c, d = json.loads(out.stdout)
    except ValueError:
        check(False, f'minElevationAdvice failed: {out.stdout[:200]} {out.stderr[:300]}')
        return
    check(a and a['to'] == 35 and a['n'] == 15, f'minElevationAdvice: two empty bands gave {a}')
    check(b and b['to'] == 25, f'minElevationAdvice: thin second band gave {b}')
    check(c is None, f'minElevationAdvice: a band with pictures gave {c}')
    check(d is None, f'minElevationAdvice: a minimum above the band gave {d}')


def test_geo_tcp():
    """The dish's rtl_tcp server (common.sh geo_tcp): the default port, and never the Meteors' server."""
    src = open(os.path.join(ROOT, 'scripts/common.sh')).read()
    fn = src[src.index('geo_tcp() {'):]
    fn = fn[:fn.index('\n}\n') + 3]
    for geo, rx, meteor, want in (
            ('', 'rtlsdr', '', '- - none'),
            ('192.168.1.50', 'rtlsdr', '192.168.1.50:1234', '192.168.1.50 1234 ok'),   # unused address: no clash
            ('dish.lan:1235', 'rtltcp', 'dish.lan', 'dish.lan 1235 ok'),
            ('Dish.lan', 'rtltcp', 'dish.lan:1234', 'Dish.lan 1234 taken'),
            ('127.0.0.1:1234', 'rtltcp', '', '127.0.0.1 1234 taken')):
        out = subprocess.run(['bash', '-c', fn + 'geo_tcp'], capture_output=True, text=True, timeout=10,
                             env=dict(os.environ, GEO_RTLTCP_ADDRESS=geo, RECEIVER_TYPE=rx, RTLTCP_ADDRESS=meteor)).stdout.strip()
        check(out == want, f'geo_tcp {geo!r} with the Meteors on {rx} {meteor!r}: {out!r}, not {want!r}')
    import geo_sats
    check(geo_sats.plan('ELEKTRO-L5', 'hrit', 'rtltcp')['rate'] == 2.4e6, 'Elektro HRIT through rtl_tcp at 2.4 MS/s')
    check(not geo_sats.plan('GK-2A', 'hrit', 'rtltcp')['ok'], 'GK-2A HRIT is too wide for rtl_tcp')


def test_tle_ahead():
    import datetime, subprocess, tempfile
    import backup_tle as b
    now = datetime.datetime.now(datetime.timezone.utc)

    def pair(norad, days):
        t = now + datetime.timedelta(days=days)
        out = []
        for s in ('1 %sU 23091A   %s.50000000  .00000100  00000-0  50000-4 0  999' % (norad, t.strftime('%y%j')),
                  '2 %s  98.6000 100.0000 0005000 100.0000 260.0000 14.2400000012345' % norad):
            s = s.ljust(68)[:68]
            out.append(s + str(sum(int(c) if c.isdigit() else c == '-' for c in s) % 10))
        return out
    check(b.valid('57166', *pair(57166, -1)) is not None, 'TLE of yesterday is used')
    check(b.valid('57166', *pair(57166, 11)) is None, 'TLE dated 11 days ahead is refused')
    eve = datetime.datetime(2026, 12, 31, 12, tzinfo=datetime.timezone.utc)
    check(not b.ahead('1 57166U 23091A   27001.5', eve) and b.ahead('1 57166U 23091A   27012.5', eve), 'new year: tomorrow is fine, later is not')
    for days, want in ((-1, 0), (11, 1)):
        with tempfile.NamedTemporaryFile('w', suffix='.tle') as f:
            f.write('\n'.join(['METEOR-M2 3'] + pair(57166, -1) + ['METEOR-M2 4'] + pair(59051, days)) + '\n'); f.flush()
            fn = subprocess.run(['sed', '-n', '/^tle_file_ok()/,/^}/p', os.path.join(ROOT, 'scripts/common.sh')], capture_output=True, text=True).stdout
            r = subprocess.run(['bash', '-c', fn + 'tle_file_ok "$1"', 'x', f.name]).returncode
            check((r != 0) == bool(want), 'tle_file_ok, orbit %+d days' % days)


def test_enhance():
    """enhance_images.py: long gaps are missing, short ones and dark pixels aren't; the poor end is cut; values of channels stay."""
    import subprocess, tempfile
    import numpy as np
    from PIL import Image
    import enhance_images as e
    a = np.full((1000, 400), 90, np.uint8)
    a[300:320] = 0; a[500:600, 100:200] = 0; a[10, 10] = 0
    m = e.lost(a)
    check(not m[310, 50] and not m[10, 10] and m[550, 150] and not m[550, 50], 'enhance: what counts as missing')
    check(e.span([0] * 600 + [1] * 200 + [.3] * 50) == (0, 600), 'enhance: the poor end is cut')
    check(e.span([.5] * 100 + [1] * 200) == (0, 300), 'enhance: a pass too short to cut stays whole')
    a[800:] = 0
    with tempfile.TemporaryDirectory() as d:
        rgb = np.repeat(a[..., None], 3, 2); rgb[a == 0] = 230                      # missing drawn as cloud
        for n in (1, 2, 4):
            Image.fromarray(a).save(f'{d}/msu_mr_MSU-MR_Channel_{n}_corrected.png')
        line = rgb.copy(); line[:, 250] = (255, 255, 0)
        for name in ('MSA', 'MCIR'):
            Image.fromarray(rgb).save(f'{d}/msu_mr_rgb_{name}_corrected.png'); Image.fromarray(line).save(f'{d}/msu_mr_rgb_{name}_corrected_map.png')
        out = subprocess.run([sys.executable, e.__file__, d, d], capture_output=True, text=True).stdout
        g = lambda n: np.asarray(Image.open(f'{d}/msu_mr_{n}.png'))
        check('2 pictures' in out and (g('MSU-MR_Channel_1_corrected') == a[:800]).all(), f'enhance: channels keep their values: {out}')
        for name in ('MSA', 'MCIR'):
            p = g(f'rgb_{name}_corrected_map')
            check(p.shape == (800, 400, 3) and tuple(p[550, 150]) == e.DARK and tuple(p[550, 250]) == (255, 255, 0), f'enhance: {name}: dark gap, map line kept')


def test_hrpt():
    # HRPT with the tracking dish (v1.19.0): receivers, the rotator's list, the folders, whose receiver
    import hrpt
    check(hrpt.plan('METOP-B', 'airspy_mini')['rate'] == 6e6, 'MetOp AHRPT with an Airspy Mini at 6 MS/s')
    check(not hrpt.plan('METOP-C', 'rtlsdr')['ok'] and hrpt.plan('M2-4 HRPT', 'rtlsdr')['ok'],
          'an RTL-SDR takes the Meteors\' HRPT, not the MetOps\'')
    check(hrpt.rotator_sats('M2-4 METOP-B', '') == ['M2-4-HRPT', 'METOP-B'], 'an empty rotator_sats: the dish\'s satellites')
    check(hrpt.rotator_sats('M2-4', 'METEOR-M2-3 METEOR-M2-4 M2-4-HRPT') == ['METEOR-M2-3', 'M2-4-HRPT'],
          'M2 4 in HRPT needs no second turn for its LRPT')
    check(hrpt.NIGHT_OK.search('avhrr_3_rgb_AVHRR_3b45_IR_False_Color_corrected.png') and hrpt.NIGHT_OK.search('avhrr_3_rgb_10.8um_Thermal_IR_corrected.png')
          and not hrpt.NIGHT_OK.search('avhrr_3_rgb_Natural_Color_corrected.png') and not hrpt.NIGHT_OK.search('avhrr_3_rgb_MSA_(channel_1)_corrected.png'),
          'a night pass keeps the infrared composites only')
    src = open(os.path.join(ROOT, 'scripts/common.sh')).read()
    fn = ''.join(re.search(r'^%s\(\) \{\n.*?^\}\n' % f, src, re.S | re.M).group(0) for f in ('pass_rel', 'hrpt_sdr'))
    for base, want in (('METOP-B-20270102-145555', 'hrpt/METOP-B/2027-01-02/METOP-B-20270102-145555'),
                       ('M2-4-HRPT-20270102-012949', 'hrpt/M2-4-HRPT/2027-01-02/M2-4-HRPT-20270102-012949'),
                       ('METEOR-M2-4-20270102-012949', 'meteor/METEOR-M2-4/2027-01-02/METEOR-M2-4-20270102-012949')):
        out = subprocess.run(['bash', '-c', fn + 'pass_rel "$1"', '-', base], capture_output=True, text=True).stdout.strip()
        check(out == want, f'pass_rel {base}: {out!r}, not {want!r}')
    for env, want in (({'RECEIVER_TYPE': 'rtlsdr'}, 'ok -'), ({'RECEIVER_TYPE': 'airspy_mini'}, 'taken -'),
                      ({'RECEIVER_TYPE': 'airspy_r2', 'HRPT_SDR_DEVICE': 'AA', 'USE_DEVICE_STRING': 'true', 'METEOR_M2_3_SDR_DEVICE_ID': 'BB'}, 'ok AA'),
                      ({'RECEIVER_TYPE': 'rtlsdr', 'GEO_SAT': 'GOES-19', 'GEO_RECEIVER': 'airspy_mini'}, 'taken -')):
        out = subprocess.run(['bash', '-c', fn + 'hrpt_sdr'], capture_output=True, text=True,
                             env=dict(PATH=os.environ['PATH'], HRPT_RECEIVER='airspy_mini', SATWX_HOME=ROOT, **env)).stdout.strip()
        check(out == want, f'hrpt_sdr with {env}: {out!r}, not {want!r}')
    import rtlsdr_list
    devs = [('a', 'b', '777'), ('a', 'b', '888'), ('a', 'b', '999')]
    check(rtlsdr_list.hrpt_pick('', 0, 'rtlsdr', '', '-', devs)[0] == 1, 'the first RTL-SDR that is not the Meteors\'')
    check(rtlsdr_list.hrpt_pick('', 0, 'rtlsdr', '', '888', devs)[0] == 2, 'nor the geostationary dish\'s')
    check(rtlsdr_list.hrpt_pick('777', 0, 'rtlsdr', '', '-', devs)[1] == 'taken', 'the Meteors\' dongle is refused')


def test_recordings():
    """Notes of running recordings (recording_note.sh) and the links made of them (Lib\\Recordings)."""
    import tempfile
    import time
    with tempfile.TemporaryDirectory() as d:
        note = os.path.join(ROOT, 'scripts/recording_note.sh')
        php = ("require '%s/webpanel/Lib/Recordings.php'; eval('namespace Lib; class Security { static function https() "
               "{ return getenv(\"S\") === \"1\"; } }'); $_SERVER['HTTP_HOST'] = getenv('H');"
               "echo json_encode(Lib\\Recordings::now('%s', 'satwx'));" % (ROOT, d))

        def see(host, https='0'):
            p = subprocess.run(['php', '-d', 'display_errors=1', '-r', php], env=dict(os.environ, H=host, S=https), capture_output=True, text=True)
            try:
                return json.loads(p.stdout)
            except ValueError:
                return p.stdout + p.stderr

        def site(project, name, host, port, **env):
            subprocess.run(['bash', '-c', '. "$1"; note_site "$2"', '-', note, name],
                           env=dict(os.environ, SHARED_DIR=d, PROJECT=project, WEB_SERVER_NAME=host, WEBPANEL_PORT=port, **env))
        check(see('station.example.com') == [], 'no folder of notes: an empty list, no PHP warning')
        now = int(time.time())
        run = '. "$1"; recording_note "$2" %d %d 51.6 "$3" "$4"; echo; read -r _; recording_done' % (now, now + 600)
        procs = []
        for project, sat, serials, path in (('downlink', 'SAT-1', '7 2', '/passes#live'), ('satwx', 'METEOR-M2 4', '', '/passes#live'),
                                            ('downlink', 'SAT-2', '', '//evil.example/x')):
            p = subprocess.Popen(['bash', '-c', run, '-', note, sat, serials, path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 env=dict(os.environ, SHARED_DIR=d, PROJECT=project))
            p.stdout.readline()
            procs.append(p)
        got = see('sat.example.com', '1')
        check([r['mine'] for r in got] == [True, False, False] and got[0]['url'] == '/passes#live', f'this project\'s recording first: {got}')
        check([r['url'] for r in got[1:]] == ['', ''], f'no link while the sibling\'s address is unknown: {got}')
        site('satwx', 'Raspberry-SatWX', 'sat.example.com', '8080')
        site('downlink', 'Raspberry-Downlink', 'ham.example.com', '80')
        one = {r['sat']: r for r in see('sat.example.com', '1')}
        check(one['SAT-1']['serials'] == ['7', '2'] and one['SAT-1']['elev'] == 52 and one['SAT-1']['name'] == 'Raspberry-Downlink', f'the note\'s fields: {one}')
        check(one['SAT-2']['url'] == 'https://ham.example.com/passes', f'a path to another site is not used: {one["SAT-2"]}')
        for host, https, want in (('sat.example.com', '1', 'https://ham.example.com'), ('sat.example.com:8080', '0', 'http://ham.example.com'),
                                  ('192.168.1.20:8080', '0', 'http://192.168.1.20'), ('station.local:8080', '0', 'http://station.local'),
                                  ('bad host"', '0', None)):
            url = {r['sat']: r for r in see(host, https)}['SAT-1']['url']
            check(url == (want + '/passes#live' if want else ''), f'the link for a visitor at {host}: {url!r}')
        site('downlink', 'Raspberry-Downlink', 'localhost', '80')
        check(see('sat.example.com', '1')[1]['url'] == '', 'no public name: no link from outside')
        site('downlink', 'Raspberry-Downlink', 'x', '80', CLOUDFLARE_TUNNEL='named', CLOUDFLARE_HOSTNAME='t.example.com')
        check(see('sat.example.com', '1')[1]['url'] == 'https://t.example.com/passes#live', 'a named tunnel\'s hostname')
        procs[1].communicate(b'\n')
        check([r['mine'] for r in see('sat.example.com')] == [False, False], 'a finished recording is gone')
        procs[0].kill(); procs[0].wait()
        check([r['sat'] for r in see('sat.example.com')] == ['SAT-2'], 'the note of a killed script is skipped')
        procs[2].communicate(b'\n')


if __name__ == '__main__':
    n = test_rtlsdr_callers()
    test_meteor_check()
    test_form_coverage()
    test_changelog()
    test_spurs()
    test_satellite_carrier()
    test_signal_drop()
    test_raw_list()
    test_raw_clean()
    test_fail_reason()
    test_diagnose()
    test_expect()
    test_aerolink_handover()
    test_zipout()
    test_elevation_advice()
    test_geo_tcp()
    test_tle_ahead()
    test_enhance()
    test_hrpt()
    test_recordings()
    print(f'unit tests: {n} rtlsdr_list.py calls checked, {len(FAILS)} failures')
    sys.exit(1 if FAILS else 0)
