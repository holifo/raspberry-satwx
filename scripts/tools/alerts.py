#!/usr/bin/env python3
"""Station health checks for the Discord alerts and the Home tab (v2.17.0).

    alerts.py check     run the checks; print the Discord message to send (nothing when nothing
                        changed) and write $STATUS_DIR/alerts.json (the problems now)

Problems: the last three Meteor passes failed, an RTL-SDR from sdr.json missing on USB, a disk 95 %
full, the Pi at 80 °C or more, under-voltage now, orbits (tmp/orbit.tle) older than two days, the
HTTPS certificate (tls_auto) running out within ten days, the Meteors' RTL-SDR setting naming a
dongle that isn't connected, and no Meteor pass scheduled for the next 18 hours (v1.6.0; alerts.sh
then reschedules), and a signal weaker than the station's own average for six passes (v1.17.0). Each new problem is posted once and
again every 24 hours while it lasts; a message says when it is fixed. State in tmp/alerts-state.json.
Settings come from the environment (alerts.sh sources ~/.raspberry-satwx.conf with set -a).
"""
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine      # noqa: E402  (scripts/tools/machine.py)

E = os.environ
HOME = E.get('SATWX_HOME', os.path.expanduser('~/raspberry-satwx'))
IMAGES = E.get('IMAGE_OUTPUT', '/srv/satwx/images')
STATUS = os.path.join(IMAGES, 'live')
STATE = os.path.join(HOME, 'tmp', 'alerts-state.json')
REPEAT = 24 * 3600
NOW = int(time.time())
ACTIVE = set()           # the problems of the last run: some end later than they start


def failed_passes():
    try:
        db = sqlite3.connect('file:%s?mode=ro' % E.get('DB_FILE', os.path.join(HOME, 'db/panel.db')), uri=True, timeout=10)
        rows = db.execute("""SELECT p.sat_name, p.pass_start, p.fail_reason, d.id, IFNULL(d.decoded, 1)
            FROM predict_passes p LEFT JOIN decoded_passes d ON p.pass_start = d.pass_start
            WHERE p.sat_name LIKE 'METEOR%' AND p.pass_end < ? AND IFNULL(p.fail_reason, '') NOT IN ('daylight_only', 'sat_fault')
              AND (p.is_active = 1 OR d.id IS NOT NULL)
            ORDER BY p.pass_start DESC LIMIT 3""", (NOW - 1200,)).fetchall()
    except sqlite3.Error:
        return None
    if len(rows) < 3:
        return None
    bad = [r for r in rows if r[3] is None or r[2] or not r[4]]
    if len(bad) == 3:
        why = sorted({r[2] or 'no images' for r in bad})
        return 'The last 3 Meteor passes made no images (%s).' % ', '.join(why).replace('_', ' ')
    return None


def sdr_missing():
    try:
        with open(os.path.join(STATUS, 'sdr.json')) as f:
            listed = json.load(f)
    except (OSError, ValueError):
        return None
    serials = set()
    for p in glob.glob('/sys/bus/usb/devices/*/serial'):
        try:
            serials.add(open(p).read().strip())
        except OSError:
            pass
    gone = ['%s (serial %s, %s)' % ((d.get('model') or d.get('maker') or 'RTL-SDR').strip(), d['serial'], d.get('role', 'spare'))
            for d in listed if d.get('serial') and d['serial'] not in serials]
    return ('Receiver missing on USB: ' + '; '.join(gone) + '.') if gone else None


def disk_full():
    out = []
    for name, path in (('image disk', IMAGES), ('system disk', '/')):
        try:
            u = shutil.disk_usage(path)
        except OSError:
            continue
        pct = 100 * u.used / u.total
        if pct >= 95:
            out.append('%s %d%% full (%d MB free)' % (name, pct, u.free // 1048576))
    return ('Disk nearly full: ' + '; '.join(sorted(set(out))) + '.') if out else None


def hot():
    try:
        t = int(open('/sys/class/thermal/thermal_zone0/temp').read()) / 1000
    except (OSError, ValueError):
        return None
    return 'The %s is hot: %.0f °C (a Pi slows down from 80 °C).' % (machine.name(), t) if t >= 80 else None


def power():
    try:
        out = subprocess.run(['vcgencmd', 'get_throttled'], capture_output=True, text=True, timeout=5).stdout
        bits = int(out.strip().split('=')[1], 16)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None
    return 'Under-voltage now: the Pi\'s power supply is too weak (a weak supply also adds noise to the SDR).' if bits & 1 else None


def orbits():
    if E.get('METEOR_M2_3_SCHEDULE', 'true') != 'true' and E.get('METEOR_M2_4_SCHEDULE', 'true') != 'true':
        return None
    f = os.path.join(HOME, 'tmp', 'orbit.tle')
    try:
        age = NOW - os.path.getmtime(f)
    except OSError:
        return 'No orbits (tmp/orbit.tle): nothing can be scheduled. Run ./scripts/schedule.sh -t and look at the Live log.'
    return 'Orbits are %d days old: the TLE download keeps failing (see the Live log).' % (round(age / 86400)) if age > 2 * 86400 else None


def certificate():
    if E.get('TLS_AUTO') != 'true':
        return None
    crt = '/etc/sw1-tls/certificates/%s.crt' % E.get('WEB_SERVER_NAME', '')
    if not os.path.isfile(crt):
        return None
    try:
        out = subprocess.run(['openssl', 'x509', '-in', crt, '-noout', '-checkend', str(10 * 86400)],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return None if out.returncode == 0 else 'The HTTPS certificate runs out within 10 days: renewal is failing (see the Live log).'


def meteors_on():
    return E.get('METEOR_M2_3_SCHEDULE', 'true') == 'true' or E.get('METEOR_M2_4_SCHEDULE', 'true') == 'true'


def meteor_sdr():
    """The Meteors' RTL-SDR setting against the dongles plugged in (rtlsdr_list.py meteor)."""
    if not meteors_on() or E.get('RECEIVER_TYPE', 'rtlsdr') != 'rtlsdr':
        return None
    want = E.get('METEOR_M2_3_SDR_DEVICE_ID', '0')
    other = ''
    try:
        claims = json.load(open(os.path.join(os.path.expanduser('~/.ground-station'), 'claims-downlink.json')))
        other = next((x['serial'] for x in claims.get('dongles', []) if x.get('serial')), '')
    except (OSError, ValueError, AttributeError):
        pass
    try:
        out = subprocess.run([sys.executable, os.path.join(HOME, 'scripts/tools/rtlsdr_list.py'), 'meteor', want,
                              E.get('USE_DEVICE_STRING', 'false'), other],
                             capture_output=True, text=True, timeout=20).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return None
    if len(out) != 3:
        return None
    idx, serial, state = out
    if state == 'fallback':
        return ("The Meteor RTL-SDR '%s' is not connected: passes use the one that is (serial %s) instead. "
                "Pick it in Admin > Settings." % (want, serial))
    if state == 'none':
        return "No RTL-SDR for the Meteors: '%s' is not connected. Passes are skipped until one is." % want
    return None


def schedule_gap():
    """No active Meteor pass in the next 18 hours (two satellites give several a day)."""
    if not meteors_on() or not os.path.isfile(os.path.join(HOME, 'tmp', 'orbit.tle')):
        return None
    try:
        db = sqlite3.connect('file:%s?mode=ro' % E.get('DB_FILE', os.path.join(HOME, 'db/panel.db')), uri=True, timeout=10)
        n = db.execute("""SELECT COUNT(*) FROM predict_passes WHERE sat_name LIKE 'METEOR%'
                          AND is_active = 1 AND pass_end > ? AND pass_start < ?""", (NOW, NOW + 18 * 3600)).fetchone()[0]
    except sqlite3.Error:
        return None
    return None if n else 'No Meteor pass is scheduled for the next 18 hours: the station reschedules.'


# The Meteors' signal against the station's own (v1.17.0): each of the newest SIG_LAST passes is
# compared with the average peak SNR of the earlier passes (SIG_DAYS) that rose about as high
# (+/-12 degrees). A problem when the middle one is SIG_DROP dB or more below and nearly all are
# weaker; over when the middle one is within SIG_OVER. Tuned on the station's passes of 21/12/2026 to
# 01/01/2027: silent in the good week, a warning on 30/12 when the signal had fallen.
SIG_LAST, SIG_DAYS, SIG_DROP, SIG_OVER, SIG_NEAR, SIG_MIN = 6, 60, 2.0, 1.0, 12, 5


def signal_drop(passes, was=False):
    """passes: [(max elevation, peak SNR)], oldest first. The drop in dB, or None."""
    last, before = passes[-SIG_LAST:], passes[:-SIG_LAST]
    diff = []
    for el, snr in last:
        like = [s for e, s in before if abs(e - el) <= SIG_NEAR]
        if len(like) >= SIG_MIN:
            diff.append(snr - sum(like) / len(like))
    if len(diff) < SIG_LAST - 1:
        return None
    diff.sort()
    n = len(diff)
    mid = (diff[(n - 1) // 2] + diff[n // 2]) / 2
    if was:
        return -mid if mid < -SIG_OVER else None
    return -mid if mid <= -SIG_DROP and sum(d < 0 for d in diff) >= n - 1 else None


def weak_signal():
    if not meteors_on():
        return None
    try:
        db = sqlite3.connect('file:%s?mode=ro' % E.get('DB_FILE', os.path.join(HOME, 'db/panel.db')), uri=True, timeout=10)
        # not the passes that say nothing about the antenna: the satellite's own fault, a receiver problem
        rows = db.execute("""SELECT p.max_elev, d.snr_peak FROM decoded_passes d
            JOIN predict_passes p ON p.pass_start = d.pass_start
            WHERE p.sat_name LIKE 'METEOR%' AND d.snr_peak IS NOT NULL AND p.pass_start > ?
              AND IFNULL(d.carrier_s, 0) < 30
              AND IFNULL(p.fail_reason, '') NOT IN ('sat_fault', 'receiver', 'no_samples', 'no_sdr', 'sdr_busy')
            ORDER BY p.pass_start""", (NOW - SIG_DAYS * 86400,)).fetchall()
    except sqlite3.Error:
        return None
    drop = signal_drop([(float(e), float(s)) for e, s in rows], 'signal' in ACTIVE)
    return ('The Meteor signal is about %.0f dB weaker than this station\'s own average (the last %d passes against earlier '
            'ones of the same height). Check the antenna, the cable and its connectors, and what was plugged in nearby.'
            % (drop, SIG_LAST)) if drop else None


CHECKS = [('passes', failed_passes), ('sdr', sdr_missing), ('disk', disk_full), ('hot', hot),
          ('power', power), ('orbits', orbits), ('cert', certificate), ('meteor_sdr', meteor_sdr),
          ('schedule', schedule_gap), ('signal', weak_signal)]


def main():
    try:
        state = json.load(open(STATE))
    except (OSError, ValueError):
        state = {}
    ACTIVE.update(state)
    now = {}
    for key, fn in CHECKS:
        try:
            text = fn()
        except Exception as e:      # a broken check must not stop the others
            print('check %s failed: %s' % (key, e), file=sys.stderr)
            text = (state.get(key) or {}).get('text')
        if text:
            now[key] = text
    lines = []
    for key, text in now.items():
        old = state.get(key)
        if not old:
            state[key] = {'since': NOW, 'sent': NOW, 'text': text}
            lines.append('⚠️ ' + text)
        else:
            old['text'] = text
            if NOW - old.get('sent', 0) >= REPEAT:
                old['sent'] = NOW
                lines.append('⚠️ Still: ' + text)
    for key in list(state):
        if key not in now:
            lines.append('✅ Fixed: ' + state[key]['text'])
            del state[key]
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE + '.tmp', 'w') as f:
        json.dump(state, f)
    os.replace(STATE + '.tmp', STATE)
    os.makedirs(STATUS, exist_ok=True)
    with open(os.path.join(STATUS, 'alerts.json.tmp'), 'w') as f:
        json.dump({'made': NOW, 'alerts': [{'key': k, 'since': v['since'], 'text': v['text']} for k, v in state.items()]}, f)
    os.replace(os.path.join(STATUS, 'alerts.json.tmp'), os.path.join(STATUS, 'alerts.json'))
    if lines:
        print('\n'.join(lines))


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        main()
    else:
        print(__doc__.strip())
        sys.exit(2)
