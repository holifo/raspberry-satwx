#!/bin/bash
#
# Purpose: Test the web panel on a development machine (not on the Pi).
#
#   1. Copies webpanel/ to a temporary folder and runs `composer install`.
#   2. Renders Config/Config.php from ansible/roles/webserver/templates/Config.php.j2
#      with config/settings.yml and ansible/group_vars/all.yml (strict: a missing
#      setting is an error). The admin login is switched off for the test.
#   3. Seeds a SQLite database from db_migrations/ with sample passes and captures,
#      writes a sample output.log and sample images, and copies the Meteor orbits
#      from scripts/dev/fixtures/meteor.tle.
#   4. Points the CDN links (Bootstrap, Font Awesome, jQuery, d3, topojson,
#      satellite.js, world-atlas) at local npm copies, because a sandbox or an
#      offline machine can't reach the CDNs.
#   5. Serves it with `php -S`, checks every page returns 200 with no PHP/Twig
#      errors, and takes screenshots in light and dark mode at 1000 px and 390 px.
#
# Requirements: php (sqlite3, mbstring, intl), composer, python3 with PyYAML and
#               Jinja2, npm, and Chrome or Chromium. ImageMagick is optional
#               (sample images).
#
# Usage:
#   ./scripts/dev/test_webpanel.sh [-o OUTPUT_DIR] [-k] [-p "/passes /log"]
#     -o  where to write screenshots (default: ./webpanel-test-output)
#     -k  keep the temporary web panel copy and print its path
#     -p  space-separated list of pages to test (default: all)
#
# Exit status: 0 when every page passes, 1 otherwise.

set -u

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${PWD}/webpanel-test-output"
KEEP=0
PAGES="/ /home /passes /passes?view=timeline /best /feed /latest /stats /stats?days=30 /satellite /about /about#changes /about#antennas /captures?page_no=1 /captures/listImages?pass_id=1 /captures/listImages?pass_id=2 /captures/listImages?pass_id=5 /captures/listImages?pass_id=GEO_ID /captures/listImages?pass_id=HRPT_ID /daily /satellite/map /admin/passes /admin/captures?page_no=1 /admin/settings /admin/scan /admin/reception /admin/rotator /rotator/plan /rotator/live /admin/analytics /admin/analytics?days=7 /admin/security /log"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/sw1-webtest"

while getopts ":o:kp:" opt; do
  case $opt in
    o) OUT="$OPTARG" ;;
    k) KEEP=1 ;;
    p) PAGES="$OPTARG" ;;
    *) sed -n '2,32p' "$0"; exit 2 ;;
  esac
done

say()  { echo -e "\033[1;34m==>\033[0m $*"; }
fail() { echo -e "\033[1;31mERROR:\033[0m $*" >&2; exit 2; }

# ---- requirements -------------------------------------------------------------
for bin in php composer python3 npm; do
  command -v $bin >/dev/null || fail "$bin is not installed"
done
for ext in sqlite3 mbstring intl; do
  php -m | grep -qi "^$ext$" || fail "PHP extension '$ext' is missing"
done
python3 -c "import yaml, jinja2" 2>/dev/null || fail "python3 needs PyYAML and Jinja2 (pip install pyyaml jinja2)"
CHROME=""
for c in google-chrome google-chrome-stable chromium chromium-browser; do
  command -v $c >/dev/null && { CHROME=$c; break; }
done
[ -n "$CHROME" ] || fail "Chrome or Chromium is not installed"
HAVE_IM=0; command -v convert >/dev/null && HAVE_IM=1

WORK="$(mktemp -d /tmp/sw1-webtest.XXXXXX)"
cleanup() {
  [ -n "${PHP_PID:-}" ] && kill "$PHP_PID" 2>/dev/null
  [ -n "${ROT_PID:-}" ] && kill "$ROT_PID" 2>/dev/null
  if [ "$KEEP" -eq 1 ]; then echo "Kept test copy: $WORK"; else rm -rf "$WORK"; fi
}
trap cleanup EXIT

# ---- web panel copy and PHP dependencies ----------------------------------------
say "Copying web panel to $WORK"
cp -r "$REPO/webpanel" "$WORK/wp"
cp "$REPO/VERSION" "$WORK/wp/VERSION"
cp "$REPO/CHANGELOG.md" "$WORK/wp/CHANGELOG.md"
(cd "$WORK/wp" && composer install -q --no-interaction) || fail "composer install failed"

# ---- config, sample data ------------------------------------------------------------
say "Rendering Config.php and seeding sample data"
python3 - "$REPO" "$WORK" "$HAVE_IM" <<'PY' || fail "preparing the test copy failed"
import sys, os, re, json, glob, sqlite3, time, subprocess, shutil, yaml, jinja2
repo, work, have_im = sys.argv[1], sys.argv[2], sys.argv[3] == '1'
wp = os.path.join(work, 'wp')
srv = os.path.join(work, 'srv')

# settings + group vars, resolving the group vars' own templates
v = yaml.safe_load(open(os.path.join(repo, 'config/settings.yml')))
v.update(yaml.safe_load(open(os.path.join(repo, 'ansible/group_vars/all.yml'))))
# the antenna rotator on (Admin > Rotator, the live box; TEST_ROTATOR=0 leaves it off)
if os.environ.get('TEST_ROTATOR', '1') == '1':
    v['rotator_enable'] = True
# the HRPT dish's passes and pictures (hrpt_sats, docs/hrpt.md; TEST_HRPT=0 leaves them out)
if os.environ.get('TEST_HRPT', '1') == '1':
    v['hrpt_sats'] = 'M2-4 METOP-B METOP-C'
v.update(target_user='tester', system_timezone={'stdout': 'Europe/Athens'},
         raspbian_version={'stdout': os.environ.get('TEST_CODENAME', 'bookworm')},
         system_architecture='arm64')
env = jinja2.Environment(undefined=jinja2.StrictUndefined)
for _ in range(3):
    for k, val in list(v.items()):
        if isinstance(val, str) and '{{' in val:
            v[k] = env.from_string(val).render(**v)
v.update(db_file=os.path.join(work, 'panel.db'), images_output=os.path.join(srv, 'images'),
         audio_output=os.path.join(srv, 'audio'),
         animation_output=os.path.join(srv, 'videos/RollingAnimation.webm'),
         log_file=os.path.join(work, 'output.log'))
tpl = open(os.path.join(repo, 'ansible/roles/webserver/templates/Config.php.j2')).read()
cfg = env.from_string(tpl).render(**v).replace("const LOCK_ADMIN = 'true'", "const LOCK_ADMIN = 'false'")
# Admin > Settings runs scripts/settings_web.sh show from this repo, as the user running the test
# (no sudo when PHP already runs as the station user)
import getpass
cfg = cfg.replace("const STATION_USER = 'tester'", "const STATION_USER = '%s'" % getpass.getuser())
cfg = cfg.replace("const SATWX_HOME = '%s'" % v['satwx_home'], "const SATWX_HOME = '%s'" % repo)
os.makedirs(os.path.join(wp, 'Config'), exist_ok=True)
os.makedirs(os.path.join(srv, 'images/thumb'), exist_ok=True)
os.makedirs(os.path.join(srv, 'images', 'live'), exist_ok=True)   # status files (v2.8.0)
if os.environ.get('TEST_ROTATOR', '1') == '1':
    import math as _m
    _now = int(time.time())
    _track = [[round((200 + 160 * k / 40) % 360, 1), round(5 + 70 * _m.sin(_m.pi * k / 40), 1)] for k in range(41)]
    json.dump({'state': 'tracking', 'sat': 'METEOR-M2 3', 'project': 'satwx', 'start': _now - 240,
               'end': _now + 7200, 'lead': 60, 'mode': 'normal', 'max_elev': 75, 'track': _track,
               'az': 268.4, 'el': 61.2, 'taz': 270.1, 'tel': 62.0, 'updated': _now + 7200, 'pid': 0},
              open(os.path.join(srv, 'images', 'live', 'rotator.json'), 'w'))
open(os.path.join(wp, 'Config/Config.php'), 'w').write(cfg)

# Meteor orbits for the live map (a fixed sample: the map propagates it to now)
shutil.copy(os.path.join(repo, 'scripts/dev/fixtures/meteor.tle'), os.path.join(wp, 'App/Static/meteor.tle'))
if os.environ.get('TEST_HRPT', '1') == '1':          # schedule_hrpt.sh adds the MetOps'
    open(os.path.join(wp, 'App/Static/meteor.tle'), 'a').write(open(os.path.join(repo, 'scripts/dev/fixtures/metop.tle')).read())

# database: schema from the migrations, then sample passes and captures
db = sqlite3.connect(v['db_file'])
for f in sorted(glob.glob(os.path.join(repo, 'db_migrations/*.sql'))):
    db.executescript(open(f).read())
now = int(time.time())
start = now - 3 * 3600
for i in range(10):
    sat = 'METEOR-M2 3' if i % 2 == 0 else 'METEOR-M2 4'
    s = start + i * 5400
    db.execute('INSERT INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, '
               'pass_start_azimuth, direction, azimuth_at_max) VALUES (?,?,?,?,?,?,?,?)',
               (sat, s, s + 780, [34, 61, 22, 47, 18, 72, 29, 55, 40, 25][i], 1,
                [12, 190, 340, 165, 20, 200, 350, 170, 15, 185][i], ['Southbound', 'Northbound'][i % 2], [101, 260][i % 2]))
# why today's two finished passes gave nothing (receive_meteor.sh's pass_fail_reason)
db.execute("UPDATE predict_passes SET fail_reason = 'no_signal', fail_detail = '1.4|0|900' WHERE pass_start = ?", (start,))
db.execute("UPDATE predict_passes SET fail_reason = 'no_lock', fail_detail = '4.6|0|900' WHERE pass_start = ?", (start + 5400,))
# TEST_HEALTH=1: a third failed pass before them, so the Passes page shows the station warning
if os.environ.get('TEST_HEALTH') == '1':
    db.execute('INSERT INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, '
               'pass_start_azimuth, direction, azimuth_at_max, fail_reason, fail_detail) VALUES (?,?,?,?,?,?,?,?,?,?)',
               ('METEOR-M2 4', start - 5400, start - 4620, 44, 1, 20, 'Northbound', 100, 'receiver', 'NULL|NULL|12'))
# TEST_LIVE_METEOR=1: a Meteor pass being recorded now, with its live picture (live_preview.sh),
# so the live decode panel shows the picture box (SatDump's /api is absent: "Waiting for SatDump")
if os.environ.get('TEST_LIVE_METEOR') == '1':
    db.execute('INSERT INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, '
               'pass_start_azimuth, direction, azimuth_at_max) VALUES (?,?,?,?,?,?,?,?)',
               ('METEOR-M2 4', now - 240, now + 540, 61, 1, 190, 'Southbound', 100))
    json.dump({'sat': 'METEOR-M2 4', 'start': now - 230, 'end': now + 530, 'samplerate': 1024000,
               'frequency': 137.9, 'max_elev': 61, 'port': 9, 'preview': True},
              open(os.path.join(srv, 'images', 'live', 'live.json'), 'w'))
    pic = os.environ.get('TEST_LIVE_PICTURE', '')
    if pic and os.path.isfile(pic):
        shutil.copy(pic, os.path.join(srv, 'images', 'live', 'live-preview.jpg'))
    elif have_im:
        subprocess.run(['convert', '-size', '480x620', 'plasma:gray20-white', '-colorspace', 'Gray',
                        os.path.join(srv, 'images', 'live', 'live-preview.jpg')], check=False)
    json.dump({'start': now - 230, 'made': now - 20, 'channel': 2, 'lines': 1640},
              open(os.path.join(srv, 'images', 'live', 'live-preview.json'), 'w'))
# the update check's result (scripts/update_check.sh): TEST_UPDATE=ok (default) | update | install |
# error | off | none (no file)
ust = os.environ.get('TEST_UPDATE', 'ok')
if ust != 'none':
    ver = open(os.path.join(repo, 'VERSION')).read().strip()
    nxt = ver.rsplit('.', 1)[0] + '.' + str(int(ver.rsplit('.', 1)[1]) + 1)
    json.dump({'status': ust, 'installed': ver, 'repo': nxt if ust == 'install' else ver,
               'latest': '' if ust in ('off', 'error') else (nxt if ust in ('update', 'install') else ver),
               'behind': 4 if ust == 'update' else 0, 'dirty': 0,
               'releases': 'https://github.com/holifo/raspberry-satwx/releases', 'checked': now - 3600,
               'error': 'fatal: unable to access the repository: Could not resolve host: github.com' if ust == 'error' else ''},
              open(os.path.join(srv, 'images', 'live', 'update.json'), 'w'))
# the Home tab's space weather (scripts/space_weather.sh): TEST_KP=<value> (default 3.33), none = no file
kp = os.environ.get('TEST_KP', '3.33')
if kp != 'none':
    json.dump({'kp': float(kp), 'kp_time': now - 5400, 'max24': max(float(kp), 4.0), 'forecast': 5.33,
               'made': now - 600, 'source': 'NOAA SWPC'},
              open(os.path.join(srv, 'images', 'live', 'space.json'), 'w'))
# TEST_SDRS=1: two RTL-SDRs (schedule.sh's sdr.json), the Meteors on the Blog V4, Raspberry-Downlink's
# dongle beside it; the dev machine has neither on USB, so the card shows them as missing
if os.environ.get('TEST_SDRS') == '1':
    json.dump([{'index': 0, 'maker': 'Realtek', 'model': 'RTL2838UHIDIR', 'serial': '10000001', 'role': 'downlink'},
               {'index': 1, 'maker': 'RTLSDRBlog', 'model': 'Blog V4', 'serial': '00000004', 'role': 'meteor'}],
              open(os.path.join(srv, 'images', 'live', 'sdr.json'), 'w'))
# a station photo for the About page (scripts/station_photo.sh) with TEST_STATION_PHOTO=1, or
# TEST_STATION_PHOTO=file to use a real picture
sp = os.environ.get('TEST_STATION_PHOTO', '')
if sp:
    from PIL import Image, ImageDraw
    os.makedirs(os.path.join(srv, 'images', 'station'), exist_ok=True)
    out = os.path.join(srv, 'images', 'station', 'photo.jpg')
    if os.path.isfile(sp):
        im = Image.open(sp).convert('RGB'); im.thumbnail((1600, 1600)); im.save(out, quality=85)
    else:
        w, h = 1200, 800
        im = Image.new('RGB', (w, h)); d = ImageDraw.Draw(im)
        for y in range(h):   # evening sky
            t = y / h; d.line([(0, y), (w, y)], fill=(int(30 + 200 * t), int(60 + 90 * t), int(140 - 40 * t)))
        d.rectangle([0, 620, w, h], fill=(40, 46, 38))
        d.rectangle([592, 300, 608, 640], fill=(70, 70, 70))          # mast
        for k in range(6):                                            # a QFH-ish helix
            y = 200 + k * 18; d.arc([560, y, 640, y + 40], 0, 180, fill=(220, 220, 220), width=4)
        im.save(out, quality=85)
    json.dump({'caption': 'QFH antenna on the roof (test picture)', 'made': now},
              open(os.path.join(srv, 'images', 'station', 'photo.json'), 'w'))
for i in range(6):
    fp = 'METEOR-M2-%d-sample%d' % (3 + i % 2, i)
    ps = now - 86400 * (i + 1)
    # the capture lists join decoded_passes to predict_passes on pass_start
    db.execute('INSERT INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, '
               'pass_start_azimuth, direction, azimuth_at_max) VALUES (?,?,?,?,?,?,?,?)',
               ('METEOR-M2 %d' % (3 + i % 2), ps, ps + 780, 30 + 7 * i, 0, 15, 'Northbound', 100))
    db.execute('INSERT INTO decoded_passes (pass_start, file_path, daylight_pass, sat_type, img_count, gain, '
               'has_spectrogram, has_pristine, has_polar_az_el, has_polar_direction, has_histogram, '
               'quality, snr_peak, snr_avg, locked_s) '
               'VALUES (?,?,?,?,?,?,?,0,?,?,0,?,?,?,?)', (ps, fp, i % 2, 0, 3, 48, int(i == 0), int(i == 0), int(i == 0),
               [86, 64, 91, 35, 72, 58][i], [9.8, 7.1, 10.4, 4.2, 8.3, 6.6][i], [6.2, 4.9, 7.0, 3.1, 5.5, 4.4][i],
               [612, 455, 640, 210, 520, 401][i]))
    if have_im:
        for suffix in ('-website-thumbnail.jpg', '-MSA_corrected.jpg', '-MCIR_corrected.jpg',
                       '-AVHRR_221_False_Color_corrected.jpg', '-3.9_um_Shortwave_IR_(Calibrated)_corrected.jpg'):
            for d in ('images', 'images/thumb'):
                subprocess.run(['convert', '-size', '300x300',
                                'plasma:' + ('steelblue-white' if i % 2 else 'navy-gray'),
                                os.path.join(srv, d, fp + suffix)], check=False)
    # the first capture also gets a kept recording and the pass graphs, drawn by the station's own script
    if i == 0:
        os.makedirs(os.path.join(srv, 'audio/meteor'), exist_ok=True)
        open(os.path.join(srv, 'audio/meteor', fp + '.cadu'), 'wb').write(os.urandom(3 * 1048576))
        tle = os.path.join(wp, 'App/Static/meteor.tle')
        g0, g1 = now - 1800, now - 600
        try:   # use a real pass over the station when ephem is available
            import ephem, datetime
            l = open(tle).read().split('\n')
            o = ephem.Observer(); o.lat, o.lon, o.horizon = '37.983810', '23.727539', '0'
            o.date = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(hours=12)
            best = None
            for _ in range(8):
                p = o.next_pass(ephem.readtle(*l[:3]))
                if best is None or p[3] > best[3]: best = p
                o.date = p[4] + ephem.minute
            g0 = int(ephem.Date(best[0]).datetime().replace(tzinfo=datetime.timezone.utc).timestamp())
            g1 = int(ephem.Date(best[4]).datetime().replace(tzinfo=datetime.timezone.utc).timestamp())
        except Exception:
            pass
        for kind, suffix in (('azel', '-polar-azel.jpg'), ('direction', '-polar-direction.png')):
            out = os.path.join(srv, 'images', fp + suffix)
            r = subprocess.run([sys.executable, '-I', os.path.join(repo, 'scripts/image_processors/polar_plot.py'),
                                'METEOR-M2 3', tle, str(g0), str(g1), '37.983810', '23.727539',
                                '15', 'Southbound', out, kind], capture_output=True, text=True)
            if r.returncode == 0 and have_im:
                subprocess.run(['convert', out, '-resize', '300x', os.path.join(srv, 'images/thumb', fp + suffix)])
            elif r.returncode:
                print('  (pass graph skipped: %s)' % (r.stderr.strip().splitlines() or ['error'])[-1])
        # spectrogram from a made-up pass (signal rising and setting, Doppler drift, decoder lock)
        import numpy as np
        rng = np.random.default_rng(3); fs = 1.024e6; nb = 4096; T = 2 * max(60, g1 - g0)   # a row every 0.5 s
        fr = (np.arange(nb) - nb / 2) * fs / nb
        x = np.arange(T) / T; amp = np.sin(np.pi * x) ** 1.5
        fft = (-50 + rng.normal(0, 1.2, (T, nb)) + (amp * 16)[:, None]
               * np.exp(-((fr[None, :] - (3200 * np.cos(np.pi * x))[:, None]) / 48e3) ** 8)).astype(np.float32)
        snr = np.maximum(0, amp * 11 + rng.normal(0, 0.4, T)); lock = (snr > 3.5).astype(int)
        npz = os.path.join(work, 'spectro.npz')
        np.savez_compressed(npz, t=g0 + np.arange(T) * 0.5, fft=fft, snr=snr, freq=np.zeros(T), ber=np.zeros(T),
                            vlock=lock, dlock=lock, samplerate=fs)
        # map files (v1.6.0): a made-up swath over the eastern Mediterranean through geo_export.py
        try:
            from PIL import Image, ImageDraw
            sw = Image.new('RGBA', (480, 400), (0, 0, 0, 0)); dr = ImageDraw.Draw(sw)
            dr.polygon([(120, 0), (330, 0), (400, 400), (190, 400)], fill=(90, 120, 170, 255))
            sw.save(os.path.join(work, 'swath.png'))
            subprocess.run([sys.executable, '-I', os.path.join(repo, 'scripts/image_processors/geo_export.py'),
                            os.path.join(work, 'swath.png'), '15', '48', '0.05', os.path.join(srv, 'images', fp),
                            '--name', 'METEOR-M2 3 sample'], capture_output=True)
        except Exception as e:
            print('  (map files skipped: %s)' % e)
        out = os.path.join(srv, 'images', fp + '-spectrogram.png')
        r = subprocess.run([sys.executable, '-I', os.path.join(repo, 'scripts/image_processors/spectrogram.py'), 'render',
                            npz, out, 'METEOR-M2 3', tle, '37.983810', '23.727539', '15'], capture_output=True, text=True)
        if r.returncode == 0 and have_im:
            subprocess.run(['convert', out, '-resize', '300x', os.path.join(srv, 'images/thumb', fp + '-spectrogram.png')])
            full = out[:-4] + '-full.jpg'
            if os.path.exists(full):
                subprocess.run(['convert', full, '-resize', '300x220!', os.path.join(srv, 'images/thumb', fp + '-spectrogram-full.jpg')])
        elif r.returncode:
            print('  (spectrogram skipped: %s)' % (r.stderr.strip().splitlines() or ['error'])[-1])

# every pass keeps its page (v1.57.0): today's two failed Meteor passes, and a month of history
# for the Captures overview (TEST_HISTORY=0 leaves the month out). Passes that gave nothing show
# a spectrogram-like thumbnail.
import random
rnd = random.Random(7)
def spectro_thumb(fp):
    if have_im:
        t = os.path.join(srv, 'images/thumb', fp + '-website-thumbnail.jpg')
        if not os.path.exists(spectro_thumb.master):
            subprocess.run(['convert', '-size', '300x200', 'xc:#0b1220', '-fill', '#1d3a6b', '-draw', 'rectangle 140,0 160,200',
                            '-attenuate', '0.6', '+noise', 'Gaussian', '-blur', '0x1', spectro_thumb.master], check=False)
        shutil.copy(spectro_thumb.master, t)
spectro_thumb.master = os.path.join(work, 'spectro-thumb.jpg')
def history_pass(sat, ps, elev, decoded, quality=None, sat_type=0, img_count=0, fp=None, fail=None):
    # a real station's name (<SAT>-YYYYmmdd-HHMMSS), so sort_files.py moves them like on a Pi (v2.8.0)
    fp = fp or '%s-%s' % (sat.replace(' ', '-'), time.strftime('%Y%m%d-%H%M%S', time.gmtime(ps)))
    db.execute('INSERT OR IGNORE INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, '
               'pass_start_azimuth, direction, azimuth_at_max, fail_reason) VALUES (?,?,?,?,?,?,?,?,?)',
               (sat, ps, ps + 700, elev, 0, 20, ['Southbound', 'Northbound'][ps % 2], 110, fail))
    db.execute('INSERT INTO decoded_passes (pass_start, file_path, daylight_pass, sat_type, img_count, decoded, gain, '
               'has_spectrogram, has_pristine, has_polar_az_el, has_polar_direction, has_histogram, quality) '
               'VALUES (?,?,?,?,?,?,40,1,0,0,0,0,?)', (ps, fp, int((ps // 3600) % 24 in range(6, 18)), sat_type, img_count,
                                                     int(decoded), quality))
    if decoded:
        src = os.path.join(srv, 'images/thumb', 'METEOR-M2-3-sample0-website-thumbnail.jpg')
        if have_im and sat_type == 0 and os.path.exists(src):
            shutil.copy(os.path.join(srv, 'images/thumb', 'METEOR-M2-3-sample0-website-thumbnail.jpg'),
                        os.path.join(srv, 'images/thumb', fp + '-website-thumbnail.jpg'))
    else:
        spectro_thumb(fp)
for ps, q in ((start, 3), (start + 5400, 12)):
    db.execute("INSERT INTO decoded_passes (pass_start, file_path, daylight_pass, sat_type, img_count, decoded, gain, "
               "has_spectrogram, has_pristine, has_polar_az_el, has_polar_direction, has_histogram, quality) "
               "VALUES (?,?,1,0,0,0,40,1,0,0,0,0,?)", (ps, 'METEOR-failed-%d' % ps, q))
    spectro_thumb('METEOR-failed-%d' % ps)
# a night pass that sent only daylight channels (v2.10.0): decoded but black, shown with a moon
dk = start - 2700
db.execute('INSERT INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, pass_start_azimuth, '
           "direction, azimuth_at_max, fail_reason, fail_detail) VALUES (?,?,?,?,1,?,?,?,'daylight_only','11.2|540|900')",
           ('METEOR-M2 3', dk, dk + 780, 38, 200, 'Northbound', 260))
db.execute("INSERT INTO decoded_passes (pass_start, file_path, daylight_pass, sat_type, img_count, decoded, gain, "
           "has_spectrogram, has_pristine, has_polar_az_el, has_polar_direction, has_histogram, quality) "
           "VALUES (?,?,0,0,0,0,40,1,0,0,0,0,86)", (dk, 'METEOR-dark-%d' % dk))
spectro_thumb('METEOR-dark-%d' % dk)
db.execute("UPDATE decoded_passes SET channels = '123' WHERE file_path = ?", ('METEOR-dark-%d' % dk,))
# the channels each sample Meteor pass sent (v2.11.0): M2-3 1, 2, 3 now, M2-4 1, 2, 4
db.execute("UPDATE decoded_passes SET channels = '123' WHERE file_path LIKE 'METEOR-M2-3-sample%'")
db.execute("UPDATE decoded_passes SET channels = '124' WHERE file_path LIKE 'METEOR-M2-4-sample%'")
if os.environ.get('TEST_HISTORY', '1') == '1':
    for day in range(7, 30):
        for k in range(rnd.randint(3, 6)):
            ps = now - day * 86400 + k * 5800 + rnd.randint(0, 900)
            q = rnd.choice([0, 5, 18, 35, 52, 64, 71, 78, 84, 90, 93])
            history_pass('METEOR-M2 %d' % (3 + k % 2), ps, rnd.randint(16, 85), q >= 30, q,
                         fail=None if q >= 30 else rnd.choice(['no_signal', 'no_lock', 'too_short']))
# what each pass records (pass_plan.py, v2.13.0), from a small station conf and two fake
# RTL-SDRs: the Meteors on #0
plan_conf = os.path.join(work, 'plan.conf')
open(plan_conf, 'w').write('RECEIVER_TYPE=rtlsdr\nMETEOR_M2_3_GAIN=49.6\nMETEOR_M2_4_GAIN=49.6\n'
    '')
penv = dict(os.environ, SW1_CONF=plan_conf, SW1_FAKE_RTLSDR='Realtek|RTL2838UHIDIR|00000001;RTLSDRBlog|Blog V4|00000002')
for sat_name, ps in db.execute("SELECT sat_name, pass_start FROM predict_passes WHERE sat_name LIKE 'METEOR%'").fetchall():
    if sat_name == 'METEOR-M2 4' and ps % 2:
        continue                     # some passes without a plan (scheduled before v2.13.0)
    r = subprocess.run(['python3', os.path.join(repo, 'scripts/tools/pass_plan.py'), sat_name, str(ps), '0'],
                       capture_output=True, text=True, env=penv)
    if r.stdout.strip() not in ('', '{}'):
        db.execute('UPDATE predict_passes SET plan = ? WHERE pass_start = ?', (r.stdout.strip(), ps))

# HRPT (v1.19.0): a MetOp pass being recorded (live/hrpt.json), coming ones, one the rotator left for a
# higher pass and a decoded one with made-up pictures
if os.environ.get('TEST_HRPT', '1') == '1':
    try:
        import numpy as np
        from PIL import Image
        hsql = ('INSERT OR REPLACE INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, pass_start_azimuth, '
                'azimuth_at_max, direction, at_job_id, fail_reason, plan) VALUES (?,?,?,?,?,?,?,?,0,?,?)')
        def hplan(name):
            r = subprocess.run(['python3', os.path.join(repo, 'scripts/tools/hrpt.py'), 'planjson', name], capture_output=True, text=True,
                               env=dict(os.environ, HRPT_RECEIVER='airspy_mini', HRPT_GAIN='18', HRPT_BIAS_TEE='true'))
            return r.stdout.strip()
        done = now - 7 * 3600 + 17
        for name, t0, dur, elev, active, az, top, dirn, why in (
                ('METOP-B', done, 742, 61, 1, 24, 98, 'Southbound', None), ('METOP-C', done + 3100, 690, 34, 1, 20, 290, 'Southbound', 'rotator'),
                ('METOP-B', now - 213, 800, 46, 1, 147, 72, 'Northbound', None), ('M2-4 HRPT', now + 9031, 760, 70, 1, 9, 286, 'Southbound', None),
                ('METOP-C', now + 9200, 700, 38, 0, 12, 280, 'Southbound', None), ('METOP-C', now + 90000, 750, 81, 1, 170, 80, 'Northbound', None)):
            db.execute(hsql, (name, t0, t0 + dur, elev, active, az, top, dirn, why, hplan(name)))
        rel = time.strftime('hrpt/METOP-B/%Y-%m-%d/METOP-B-%Y%m%d-%H%M%S', time.gmtime(done))
        yy, xx = np.mgrid[0:900, 0:1024]
        cl = np.clip(np.sin(xx / 61.0) * np.cos(yy / 47.0) + np.sin((xx + 2 * yy) / 83.0), 0, 1)[..., None]
        for root in ('images', 'images/thumb'):
            os.makedirs(os.path.dirname(os.path.join(srv, root, rel)), exist_ok=True)
        for k, pic in enumerate(('Natural_Color_corrected', '3a21_corrected', 'MCIR_corrected', 'MHS_Rainfall', 'website-thumbnail')):
            land = np.dstack([40 + 50 * np.sin(xx / 200.0 + k), 90 + 20 * np.cos(yy / 150.0 + k), 110 - 30 * np.sin(xx / 200.0 + k)])
            im = Image.fromarray(np.clip(land * (1 - cl) + 235 * cl, 0, 255).astype('uint8'))
            if pic != 'website-thumbnail':
                im.save(os.path.join(srv, 'images', rel + '-' + pic + '.jpg'), quality=85)
            im.resize((300, 264)).save(os.path.join(srv, 'images/thumb', rel + '-' + pic + '.jpg'), quality=85)
        hid = db.execute('INSERT INTO decoded_passes (pass_start, file_path, daylight_pass, sat_type, img_count, decoded, has_spectrogram, '
                         'has_polar_az_el, has_polar_direction, has_pristine, has_histogram, gain, quality, snr_peak, snr_avg, locked_s, sat_name) '
                         "VALUES (?,?,1,3,4,1,0,0,0,0,0,'18',84,14.3,11.2,623,'METOP-B')", (done, rel)).lastrowid
        open(os.path.join(work, 'hrpt_id'), 'w').write(str(hid))
        json.dump({'sat': 'METOP-B', 'mhz': '1701.3', 'start': str(now - 213), 'max_elev': '46', 'state': 'receiving', 'made': now + 3600,
                   'end': now + 587, 'lock': True, 'snr': 12.8}, open(os.path.join(srv, 'images', 'live', 'hrpt.json'), 'w'))
    except ImportError as e:
        print('  (HRPT sample skipped: %s)' % e)

# the geostationary dish (v2.21.0): a fake SatDump output tree of ELEKTRO-L5 LRIT (three full disks
# today, channels and a Natural Color composite) through the station's own geo_collect.py, and the
# receiver's state file; TEST_GEO=0 leaves it out..
# (three full disks over the last few hours)
if os.environ.get('TEST_GEO', '1') == '1':
    try:
        import numpy as np
        from PIL import Image
        db.commit()
        gh = os.path.join(work, 'geo-home')
        y, x = np.mgrid[0:600, 0:600]
        r2 = (x - 300) ** 2 + (y - 300) ** 2
        disk = r2 < 285 ** 2
        swirl = (np.sin(x / 23.0) * np.cos(y / 31.0) + np.sin((x + y) / 47.0)) * 0.5 + 0.5
        for k in range(3):
            ts = now - now % 1800 - (3 - k) * 5400
            tsd = time.strftime('%Y-%m-%d_%H-%M-%S', time.gmtime(ts))
            tsx = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(ts))
            d = os.path.join(gh, 'tmp', 'geo', 'ELEKTRO-L5-lrit', 'IMAGES', 'ELEKTRO-L5', tsd)
            os.makedirs(d, exist_ok=True)
            for ch in (1, 2, 3, 9, 10):
                a = (disk * np.clip(swirl * (0.6 + 0.08 * ch) + 0.15 * np.sin(r2 / (9000.0 + 900 * ch)), 0, 1) * 235).astype('uint8')
                Image.fromarray(a).save(os.path.join(d, 'L5_%d_%s.png' % (ch, tsx)))
            cloud = np.clip((swirl - 0.45) * 2.2, 0, 1)
            land = ((np.sin(x / 70.0 + 1) + np.cos(y / 55.0)) > 0.9).astype(float)
            base = np.dstack([25 + land * 95, 60 + land * 80, 120 - land * 60])
            rgb = (disk[..., None] * (base * (1 - cloud[..., None]) + 235 * cloud[..., None])).astype('uint8')
            Image.fromarray(rgb).save(os.path.join(d, 'msu_gs_rgb_Natural_Color.png'))
            old = now - 3600
            for f in os.listdir(d):
                os.utime(os.path.join(d, f), (old, old))
            os.utime(d, (old, old))
        genv = dict(os.environ, IMAGE_OUTPUT=os.path.join(srv, 'images'), DB_FILE=v['db_file'], SATWX_HOME=gh,
                    GEO_SAT='ELEKTRO-L5', GEO_INTERVAL='0', GEO_KEEP_DAYS='7', LAT='37.98', LON='23.73', ALT='100')
        r = subprocess.run(['python3', os.path.join(repo, 'scripts/tools/geo_collect.py'), 'collect'],
                           capture_output=True, text=True, env=genv)
        print('  geostationary: ' + (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1])
        sys.path.insert(0, os.path.join(repo, 'scripts/tools'))
        import geo_sats
        gaz, gel = geo_sats.look('ELEKTRO-L5', 37.98, 23.73, 100)
        json.dump({'state': 'receiving', 'sat': 'ELEKTRO-L5', 'lon': 76.0, 'mode': 'lrit', 'mhz': 1691.0, 'rate': 1024000,
                   'receiver': 'rtlsdr', 'start': now - 7200, 'az': gaz, 'el': gel, 'gain': 40, 'snr': 6.4,
                   'lock': True, 'ber': 0.012, 'api': True, 'made': now + 3600},
                  open(os.path.join(srv, 'images', 'live', 'geo.json'), 'w'))
    except ImportError as e:
        print('  (geostationary sample skipped: %s)' % e)
# Admin > Reception (v2.17.0): a frequency error, gains and a track across the sky for the Meteor
# passes (a dongle about 2.5 ppm fast, worse to the south-west), TEST_RECEPTION=0 leaves them out
if os.environ.get('TEST_RECEPTION', '1') == '1':
    import math, random
    rnd = random.Random(7)
    rows = db.execute('SELECT id, pass_start FROM decoded_passes WHERE sat_type < 3 ORDER BY pass_start').fetchall()
    sat_type_of = dict(db.execute('SELECT id, sat_type FROM decoded_passes').fetchall())
    for k, (cid, ps) in enumerate(rows):
        az0 = rnd.choice([10, 35, 160, 200, 230, 340]); top = rnd.randint(18, 85)
        sky = []
        for m in range(0, 80):
            f = m / 79.0
            el = int(top * math.sin(math.pi * f)); az = int(az0 + 170 * f) % 360
            south_west = 190 <= az <= 260
            lock = 0 if el < (25 if south_west else 9) else min(100, 40 + 2 * el)
            sky.append([az, el, lock, max(0, int(el / 6 + rnd.uniform(-1, 1)))])
        db.execute('UPDATE decoded_passes SET freq_offset = ?, ppm = 0, gain = ?, sky = ? WHERE id = ?',
                   (int(345 + rnd.gauss(0, 40)), [40, 44, 48][k % 3], json.dumps(sky, separators=(',', ':')), cid))
        # steady lines (v1.6.0): one inside the signal on most passes, two outside on some
        sp = []
        if k % 4 != 3:
            sp.append([137.87, round(rnd.uniform(9, 14), 1), rnd.randint(85, 100), 1])
        if k % 2 == 0:
            sp += [[137.69, round(rnd.uniform(6, 8), 1), 100, 0], [138.09, 7.4, 96, 0]]
        if sat_type_of.get(cid, 0) < 2:
            db.execute('UPDATE decoded_passes SET spurs = ? WHERE id = ?', (json.dumps(sp, separators=(',', ':')), cid))
    json.dump({'running': False, 'pid': 1, 'started': now - 300, 'made': now - 280, 'devices': [
        {'index': 0, 'serial': '00000001', 'name': 'RTL2838UHIDIR', 'role': 'meteor', 'gain': '30', 'samples': 24000000,
         'expected': 24000000, 'noise_dbfs': -42.1, 'clip_pct': 0.0, 'level_dbfs': -28.4, 'peaks': [[137.1, 14.2]],
         'centre_mhz': 137.5, 'result': 'ok', 'notes': []},
        {'index': 1, 'serial': '00000002', 'name': 'Blog V4', 'role': 'geo', 'gain': '40', 'samples': 23990000,
         'expected': 24000000, 'noise_dbfs': -35.0, 'clip_pct': 1.2, 'level_dbfs': -6.1, 'peaks': [[1691.0, 12.0]],
         'centre_mhz': 1691.0, 'result': 'warn', 'notes': ['clipping', 'strong_signal']}],
        # a gain sweep (v2.23.0): an LNA'd Meteor dongle and the dish's
        'sweep': {'running': False, 'pid': 1, 'started': now - 200, 'made': now - 120, 'line': 'meteor=25.4 lrit=42.1', 'devices': [
            {'index': i, 'serial': '0000000%d' % (i + 1), 'role': role, 'name': name, 'centre_mhz': mhz, 'now': now_g,
             'result': 'ok', 'best': best, 'best_rise': rise, 'notes': notes,
             'steps': [dict(gain=g, noise=round(-42.7 + 10 * math.log10(1 + (ext * 10 ** (g / 20)) ** 2 / 0.36), 1),
                            level=round(-42.5 + 10 * math.log10(1 + (ext * 10 ** (g / 20)) ** 2 / 0.36) + 4, 1), clip=0.0,
                            peaks=1, top=30, rise=round(10 * math.log10(1 + (ext * 10 ** (g / 20)) ** 2 / 0.36), 1),
                            over=(ext > 0.05 and g >= 48))
                       for g in [0.9, 7.7, 14.4, 20.7, 25.4, 29.7, 33.8, 37.2, 40.2, 42.1, 44.5, 48.0, 49.6]]}
            for i, role, name, mhz, now_g, ext, best, rise, notes in
            [(0, 'meteor', 'Blog V4', 137.5, '49.6', 0.08, 25.4, 7.7, ['overload_high']),
             (1, 'geo', 'RTL2838UHIDIR', 1691.0, '30', 0.01, 42.1, 6.7, [])]]}},
        open(os.path.join(srv, 'images', 'live', 'selftest.json'), 'w'))
# Admin > Security (v2.20.0): wrong sign-ins and bans, TEST_SECURITY=0 leaves them out
if os.environ.get('TEST_SECURITY', '1') == '1':
    for i, (ip, user) in enumerate([('203.0.113.7', 'admin'), ('203.0.113.7', 'root'), ('198.51.100.20', 'admin'),
                                    ('192.168.1.23', 'admni'), ('8.8.8.8', 'test')]):
        db.execute('INSERT INTO login_fails (ts, ip, user, counted) VALUES (?,?,?,0)', (now - i * 900, ip, user))
    db.execute('INSERT INTO bans (ip, until, strikes, last, reason) VALUES (?,?,?,?,?)', ('203.0.113.7', now + 21600, 2, now - 600, '10 wrong sign-ins'))
    db.execute('INSERT INTO bans (ip, until, strikes, last, reason) VALUES (?,?,?,?,?)', ('198.51.100.20', now - 3600, 1, now - 86400, '10 wrong sign-ins'))
# likes on pictures (v1.7.0): a few on the newest Meteor captures, TEST_LIKES=0 leaves them out
if os.environ.get('TEST_LIKES', '1') == '1':
    _lrows = db.execute("SELECT file_path FROM decoded_passes WHERE sat_type < 2 AND img_count > 0 ORDER BY pass_start DESC LIMIT 6").fetchall()
    for _lk, (_lfp,) in enumerate(_lrows):
        for _lj, _limg in enumerate(['-MSA_corrected.jpg', '-MCIR_corrected.jpg', '-AVHRR_221_False_Color_corrected.jpg'][: 3 - _lk % 3]):
            for _lv in range(1 + (_lk * 5 + _lj * 3) % 9):
                db.execute('INSERT OR IGNORE INTO image_likes (pass, image, viewer, ts, ipk) VALUES (?,?,?,?,?)',
                           (_lfp, _limg, 'test%02d%02d' % (_lk, _lv), now - _lv * 3600, 'test'))
# Admin > Analytics (v2.18.0): a month of page views, TEST_ANALYTICS=0 leaves them out
if os.environ.get('TEST_ANALYTICS', '1') == '1':
    import random, time as _t
    rnd = random.Random(11)
    paths = ['/', '/', '/', '/passes', '/passes', '/captures', '/captures', '/daily', '/satellite', '/about', '/log',
             '/captures/listImages?pass_id=1', '/captures/listImages?pass_id=2']
    refs = [None] * 8 + ['google.com', 'reddit.com', 'github.com', 'discord.com']
    for d in range(30, -1, -1):
        day = _t.strftime('%Y-%m-%d', _t.localtime(now - d * 86400))
        for vi in range(rnd.randint(2, 6 + (30 - d) // 4)):
            vis = '%016x' % rnd.getrandbits(64)
            dev = rnd.choice(['desktop', 'phone', 'phone', 'tablet'])
            br = rnd.choice(['Chrome', 'Chrome', 'Safari', 'Firefox', 'Edge'])
            lang = rnd.choice(['en', 'en', 'gr', 'de', 'fr'])
            lan = 1 if vi == 0 else 0
            cc = None if lan else rnd.choice(['GR', 'GR', 'GR', 'DE', 'US', 'GB', 'IT', 'FR', 'NL', 'CY', 'AE', 'AU', 'BR', None])
            hour = rnd.choice([7, 8, 9, 12, 13, 18, 19, 20, 21, 22])
            for _ in range(rnd.randint(1, 5)):
                db.execute('INSERT INTO page_views (ts, day, hour, path, cat, visitor, device, browser, lang, referrer, lan, country) '
                           'VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                           (now - d * 86400, day, hour, rnd.choice(paths), None, vis, dev, br, lang, rnd.choice(refs), lan, cc))
# Home tab alerts and backup (scripts/alerts.sh, scripts/backup.sh): TEST_ALERTS=1
if os.environ.get('TEST_ALERTS') == '1':
    json.dump({'made': now - 60, 'alerts': [{'key': 'hot', 'since': now - 900, 'text': 'The Pi is hot: 81 °C (it slows down from 80 °C).'}]},
              open(os.path.join(srv, 'images', 'live', 'alerts.json'), 'w'))
    json.dump({'made': now - 3 * 3600, 'ok': False, 'text': '/media/usb is not there (is the USB stick or share mounted?)',
               'file': '', 'size': 0, 'dir': '/media/usb'}, open(os.path.join(srv, 'images', 'live', 'backup.json'), 'w'))
else:
    json.dump({'made': now - 60, 'alerts': []}, open(os.path.join(srv, 'images', 'live', 'alerts.json'), 'w'))
db.commit()

# band scans (Admin > Band scan): two finished scans drawn from made-up rtl_power sweeps
try:
    import importlib.util, random, math
    spec = importlib.util.spec_from_file_location('band_scan', os.path.join(repo, 'scripts/tools/band_scan.py'))
    bs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bs)
    scans = os.path.join(srv, 'scans')
    os.makedirs(scans, exist_ok=True)
    rnd = random.Random(5)
    for back, pid, sigs in ((7200, 'meteor', [(137.9e6, 60e3, 18)]), (3 * 86400, 'lband', [(1691.0e6, 60e3, 16), (1692.14e6, 40e3, 10)])):
        p = bs.preset(pid)
        sid = time.strftime('%Y%m%d-%H%M%S', time.localtime(now - back)) + '-' + pid
        csv = os.path.join(scans, sid + '.csv')
        with open(csv, 'w') as f:
            for k in range(120):
                ts = time.strftime('%Y-%m-%d, %H:%M:%S', time.localtime(now - back + k * 5))
                lo = p['start'] * 1e6
                while lo < p['stop'] * 1e6 - 1:
                    hi = min(lo + 2e6, p['stop'] * 1e6)
                    vals = []
                    for j in range(int((hi - lo) / p['bin'])):
                        fr = lo + (j + 0.5) * p['bin']
                        db = -40 + rnd.gauss(0, 1.5)
                        for sf, w, amp in sigs:
                            if abs(fr - sf) < w:
                                db = max(db, -40 + amp * (1 - abs(fr - sf) / w) * (0.6 + 0.4 * math.sin(k / 15)) + rnd.gauss(0, 1))
                        vals.append('%.2f' % db)
                    f.write('%s, %d, %d, %.2f, 1000, %s\n' % (ts, lo, hi, p['bin'], ', '.join(vals)))
                    lo = hi
        info = {'id': sid, 'preset': pid, 'name': p['name'], 'start_mhz': p['start'], 'stop_mhz': p['stop'], 'minutes': 10,
                'device': 1, 'serial': '00000002', 'model': 'Blog V4', 'role': 'geo' if pid == 'lband' else 'meteor', 'gain': '40', 'started': int(now - back),
                'ends': int(now - back + 600), 'stopped_early': False}
        info.update(bs.render(csv, os.path.join(scans, sid), p, info))
        os.remove(csv)
        json.dump(info, open(os.path.join(scans, sid + '.json'), 'w'))
except Exception as e:
    print('  (band scans skipped: %s)' % e)

# daily maps (scripts/daily_map.sh): two days of day and night maps over the sample captures
daily = os.path.join(srv, 'images/daily/meteor')
os.makedirs(os.path.join(daily, 'thumb'), exist_ok=True)
for back in (1, 2):
    day = time.strftime('%Y-%m-%d', time.localtime(now - 86400 * back))
    caps = ['METEOR-M2-%d-sample%d' % (3 + j % 2, j) for j in range(6)]
    # yesterday: one pass left off the maps, its satellite's clock wrong (daily_map.sh left_out, v1.12.1)
    left = [{'base': caps[4], 'why': 'clock', 'sat_time': 6482754219}] if back == 1 else []
    json.dump({'date': day, 'day': caps[1::2], 'night': [c for c in caps[0::2] if back != 1 or c != caps[4]],
               'left_out': left, 'bounds': [-6.9, 61.1, 63.1, 11.1],
               'size': [2800, 2000], 'deg_per_px': 0.025, 'made': now - 86400 * back + 3600,
               'composites': {'day': {'name': 'AVHRR 221', 'channels': [2, 2, 1], 'wavelengths': '0.8, 0.8, 0.6 µm'},
                              'night': {'name': '3.9 µm Shortwave IR', 'channels': [4], 'wavelengths': '3.8 µm, inverted'}},
               'projection': 'equal_earth', 'decoder': 'SatDump v1.2.3'},
              open(os.path.join(daily, day + '.json'), 'w'))
    if have_im:
        for kind, fill in (('day', 'steelblue-white'), ('night', 'gray20-gray80')):
            out = os.path.join(daily, '%s-%s.jpg' % (day, kind))
            subprocess.run(['convert', '-size', '1400x1000', 'plasma:' + fill, out], check=False)
            subprocess.run(['convert', out, '-resize', '700x', os.path.join(daily, 'thumb', os.path.basename(out))], check=False)

# time-lapse (scripts/animation.sh): one per daily-map day, a few made-up frames over Greece
tl = os.path.join(daily, 'timelapse')
os.makedirs(tl, exist_ok=True)
if have_im and shutil.which('ffmpeg'):
    tmpf = os.path.join(tl, 'frames')
    os.makedirs(tmpf, exist_ok=True)
    for j, fill in enumerate(('gray10-gray70', 'gray20-gray80', 'gray15-gray90')):
        subprocess.run(['convert', '-size', '1100x1030', 'plasma:' + fill, os.path.join(tmpf, '%04d.jpg' % j)], check=False)
    for back in (1, 2):
        day = time.strftime('%Y-%m-%d', time.localtime(now - 86400 * back))
        for ext, codec in (('webm', ['-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8']),
                           ('mp4', ['-c:v', 'libx264', '-preset', 'veryfast'])):
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', '2', '-i', os.path.join(tmpf, '%04d.jpg')]
                           + codec + ['-pix_fmt', 'yuv420p', os.path.join(tl, day + '.' + ext)], check=False)
        subprocess.run(['convert', os.path.join(tmpf, '0002.jpg'), '-resize', '640x640>', os.path.join(tl, day + '.jpg')], check=False)
        start = int(time.mktime(time.strptime(day, '%Y-%m-%d')))
        json.dump({'date': day, 'bounds': [19, 42, 30, 34], 'size': [1100, 1030], 'made': now - 600,
                   'projection': 'equal_earth', 'composite': '3.9 µm Shortwave IR',
                   'passes': [time.strftime('METEOR-M2-3-%Y%m%d-%H%M%S', time.gmtime(start + 3600 * h)) for h in (2, 9, 13, 21)]},
                  open(os.path.join(tl, day + '.json'), 'w'))
    shutil.rmtree(tmpf)

# sample log for Admin > Live log
open(v['log_file'], 'w').write(
  '11-11-2026 18:01 %s/scripts/schedule.sh INFO : Downloading new TLE files from source\n'
  '11-11-2026 18:40 %s/scripts/receive_meteor.sh INFO : Starting capture of METEOR-M2 3\n'
  '11-11-2026 18:40 %s/scripts/receive_meteor.sh DEBUG : Gain 48, bias tee off\n'
  '\x1b[32m[18:40:05 - 11/11/2026] (I) Loading pipelines from /usr/share/satdump/pipelines\x1b[m\n'
  '\x1b[36m[18:40:06 - 11/11/2026] (D) Starting meteor_m2-x_lrpt\x1b[m\n'
  '\x1b[33m\x1b[1m[18:52:41 - 11/11/2026] (W) Viterbi lost lock\x1b[m\n'
  '\x1b[31m\x1b[1m[18:54:02 - 11/11/2026] (E) Error loading plugin librtlsdr_sdr_support.so\x1b[m\n'
  '11-11-2026 18:53 %s/scripts/receive_meteor.sh WARN : Low SNR during part of the pass\n'
  '11-11-2026 18:55 %s/scripts/receive_meteor.sh ERROR : Example error line\n' % ((v['satwx_home'],) * 5))
PY

# ---- the folders of a v2.8.0 station: sort what was seeded flat (pictures per satellite and day,
# daily maps into daily/meteor, status files into live/), as step 5 of the install does
python3 "$REPO/scripts/tools/sort_files.py" "$WORK/srv/images" "$WORK/panel.db" | sed 's/^/  sorted: /'

# router: /images/... from the sample folder, everything else through index.php
cat > "$WORK/wp/router.php" <<PHP
<?php
\$u = parse_url(\$_SERVER['REQUEST_URI'], PHP_URL_PATH);
if (preg_match('#/images/(.*)\$#', \$u, \$m)) {
  \$f = '$WORK/srv/images/' . \$m[1];
  \$types = array('png' => 'image/png', 'webm' => 'video/webm', 'mp4' => 'video/mp4', 'json' => 'application/json');
  if (is_file(\$f)) { header('Content-Type: ' . (\$types[pathinfo(\$f, PATHINFO_EXTENSION)] ?? 'image/jpeg')); readfile(\$f); return true; }
  http_response_code(404); return true;
}
if (preg_match('#/videos/(.*)\$#', \$u, \$m)) {
  \$f = '$WORK/srv/videos/' . basename(\$m[1]);
  \$types = array('webm' => 'video/webm', 'mp4' => 'video/mp4', 'jpg' => 'image/jpeg');
  if (is_file(\$f)) { header('Content-Type: ' . (\$types[pathinfo(\$f, PATHINFO_EXTENSION)] ?? 'application/octet-stream')); readfile(\$f); return true; }
  http_response_code(404); return true;
}
if (preg_match('#^/recordings/(.*)\$#', \$u, \$m)) {
  \$f = '$WORK/srv/audio/meteor/' . basename(urldecode(\$m[1]));
  if (is_file(\$f)) { header('Content-Type: application/octet-stream'); header('Content-Disposition: attachment'); readfile(\$f); return true; }
  http_response_code(404); return true;
}
if (\$u !== '/' && is_file(__DIR__ . '/public' . \$u)) return false;
\$_SERVER['REQUEST_SCHEME'] = 'http';
# like nginx on the Pi (try_files … /index.php): the page gets no query string in \$_GET, only in
# REQUEST_URI (never read \$_GET in the web panel)
if (\$_SERVER['REQUEST_METHOD'] === 'GET') { \$_GET = []; }
chdir(__DIR__ . '/public');
require __DIR__ . '/public/index.php';
PHP

# ---- serve ---------------------------------------------------------------------
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
# Admin > Rotator talks to Hamlib's dummy rotator when rotctld is installed (else it shows "no answer")
ROT_PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
if command -v rotctld >/dev/null; then rotctld -m 1 -T 127.0.0.1 -t "$ROT_PORT" >/dev/null 2>&1 & ROT_PID=$!; fi
# band_scan.sh status (Admin > Band scan) runs without sudo here: give it the test copy's paths
(cd "$WORK/wp" && ROTATOR_HOST=127.0.0.1 ROTATOR_PORT="$ROT_PORT" ROTATOR_ENABLE=true SCAN_DIR="$WORK/srv/scans" DB_FILE="$WORK/panel.db" IMAGE_OUTPUT="$WORK/srv/images" \
  SW1_FAKE_RTLSDR="Realtek|RTL2838UHIDIR|00000001;RTLSDRBlog|Blog V4|00000002" \
  php -d date.timezone=Europe/Athens -S "127.0.0.1:$PORT" -t public router.php >"$WORK/php.log" 2>&1) &
PHP_PID=$!
for _ in $(seq 1 50); do curl -s -o /dev/null "http://127.0.0.1:$PORT/passes" && break; sleep 0.1; done

# ---- check pages and take screenshots ---------------------------------------------
mkdir -p "$OUT"
FAILED=0
say "Checking pages on http://127.0.0.1:$PORT"
# the first geostationary capture's id depends on how much sample history was seeded
GEO_ID=$(sqlite3 "$WORK/panel.db" "SELECT min(id) FROM decoded_passes WHERE sat_type = 2;" 2>/dev/null)
PAGES=${PAGES//GEO_ID/${GEO_ID:-1}}
PAGES=${PAGES//HRPT_ID/$(cat "$WORK/hrpt_id" 2>/dev/null || echo 1)}
for page in $PAGES; do
  code=$(curl -s -o "$WORK/page.html" -w '%{http_code}' "http://127.0.0.1:$PORT$page")
  # PHP writes "<b>Deprecated</b>:", so the tags go before the search
  errors=$(sed 's/<[^>]*>//g' "$WORK/page.html" | grep -c -i -E 'Fatal error|(Warning|Notice|Deprecated): .* on line [0-9]+|Twig\\Error|Uncaught|404 - ')
  if [ "$code" == "200" ] && [ "$errors" -eq 0 ]; then
    printf "  \033[32mPASS\033[0m  %-36s\n" "$page"
  else
    printf "  \033[31mFAIL\033[0m  %-36s HTTP %s, %s error line(s)\n" "$page" "$code" "$errors"
    sed 's/<[^>]*>//g' "$WORK/page.html" | grep -i -m3 -E 'Fatal error|(Warning|Notice|Deprecated): .* on line [0-9]+|Twig\\Error|Uncaught' | sed 's/^/        /'
    FAILED=1
  fi
  name=$(echo "$page" | sed 's#^/##; s#[/?=&\#]#_#g'); [ -z "$name" ] && name=root
  for width in 1000 390; do
    timeout -k 5 60 "$CHROME" --headless=new --no-sandbox --disable-gpu --hide-scrollbars --virtual-time-budget=6000 \
      --window-size=$width,1100 --screenshot="$OUT/${name}_${width}_light.png" \
      "http://127.0.0.1:$PORT$page" >/dev/null 2>&1
    timeout -k 5 60 "$CHROME" --headless=new --no-sandbox --disable-gpu --hide-scrollbars --virtual-time-budget=6000 \
      --force-dark-mode --blink-settings=preferredColorScheme=0 \
      --window-size=$width,1100 --screenshot="$OUT/${name}_${width}_dark.png" \
      "http://127.0.0.1:$PORT$page" >/dev/null 2>&1
  done
done

# every page in every theme (v1.18.0): contrast, sideways scrolling, cut-off and tiny text
if NODE_PATH="${NODE_PATH:-$(npm root -g 2>/dev/null)}" node -e "require('playwright')" 2>/dev/null; then
  LOOK=$(echo "$PAGES" | tr ' ' '\n' | grep -vE '^/(feed|latest|rotator/plan|rotator/live)$|^$')
  # shellcheck disable=SC2086
  if NODE_PATH="${NODE_PATH:-$(npm root -g)}" node "$(dirname "$0")/visual_check.js" "http://127.0.0.1:$PORT" "$OUT" \
      "light dark solarized nord dracula gruvbox neon" "360 1000" $LOOK; then
    printf "  \033[32mPASS\033[0m  every page in every theme\n"
  else
    head -20 "$OUT/visual.txt"; printf "  \033[31mFAIL\033[0m  the visual check (%s/visual.txt)\n" "$OUT"; FAILED=1
  fi
else
  printf "  SKIP  the visual check (no playwright)\n"
fi

# /meteor (the old Sat info tab) must send old links to /about
loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "http://127.0.0.1:$PORT/meteor")
if [ "$loc" == "301 http://127.0.0.1:$PORT/about" ]; then
  printf "  \033[32mPASS\033[0m  %-36s\n" "/meteor -> /about"
else
  printf "  \033[31mFAIL\033[0m  %-36s %s\n" "/meteor -> /about" "$loc"; FAILED=1
fi

# an address or a pass that isn't there: the page that says so, with 404 and no PHP warnings (v1.16.0)
for page in /nope /home/nope /home/__construct /captures/listImages "/captures/listImages?pass_id=999999" "/captures/listImages?pass_id[]=1"; do
  code=$(curl -s -g -o "$WORK/page.html" -w '%{http_code}' "http://127.0.0.1:$PORT$page")
  if [ "$code" == "404" ] && grep -q '</html>' "$WORK/page.html" && ! sed 's/<[^>]*>//g' "$WORK/page.html" | grep -q -E '(Warning|Deprecated|Fatal error)'; then
    printf "  \033[32mPASS\033[0m  %-36s\n" "$page -> 404"
  else
    printf "  \033[31mFAIL\033[0m  %-36s HTTP %s\n" "$page" "$code"; FAILED=1
  fi
done

# a capture with a raw recording (v1.17.0): the button, and what decoding it again gave
RAW=$(sqlite3 "$WORK/panel.db" "SELECT id || ' ' || file_path FROM decoded_passes WHERE file_path GLOB '*METEOR-M2-[34]-[0-9]*' ORDER BY id DESC LIMIT 1;")
raw_page() { curl -s "http://127.0.0.1:$PORT/captures/listImages?pass_id=${RAW%% *}"; }
raw_base=$(basename "${RAW#* }")
if [ -n "$RAW" ]; then
  echo "{\"$raw_base\":{\"start\":1,\"mb\":1840,\"frames\":0}}" > "$WORK/srv/images/live/raw.json"
  raw_page | grep -q 'action="/admin/redecode"' && echo "{\"base\":\"$raw_base\",\"state\":\"better\",\"before\":0,\"after\":1165,\"time\":1}" > "$WORK/srv/images/live/redecode.json"
  if raw_page | grep -q '1165 frames instead of 0'; then printf "  \033[32mPASS\033[0m  raw recording on the capture's page\n"
  else printf "  \033[31mFAIL\033[0m  raw recording on the capture's page\n"; FAILED=1; fi
fi

# the page's libraries come from the station itself (v1.17.0, scripts/dev/fetch_lib.sh)
if grep -rnE '(src|href|data-[a-z]+|URL)\s*=\s*.?https?://[^" ]*\.(js|css|json)\b' "$WORK/wp/App/Views" "$WORK/wp/App/Static" --include=*.html; then
  printf "  \033[31mFAIL\033[0m  a page loads a file from another site\n"; FAILED=1
fi
for f in $(grep -rhoE '/assets/lib/[A-Za-z0-9_./@-]+' "$WORK/wp/App/Views" "$WORK/wp/App/Static" | sort -u) \
         /assets/lib/fontawesome-free/webfonts/fa-{solid-900,regular-400,brands-400}.woff2; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT$f")
  [ "$code" == "200" ] || { printf "  \033[31mFAIL\033[0m  %-36s HTTP %s\n" "$f" "$code"; FAILED=1; }
done

# script errors in a real browser (a page can render and still have a script that throws)
python3 "$REPO/scripts/dev/js_errors.py" "http://127.0.0.1:$PORT" "$CHROME" $PAGES
case $? in
  0) say "No script errors" ;;
  2) say "Script check skipped (needs the playwright Python package and a browser it can start)" ;;
  *) FAILED=1 ;;
esac

if grep -q -i -E "PHP (Fatal|Warning|Parse)" "$WORK/php.log"; then
  echo "PHP server log errors:"; grep -i -E "PHP (Fatal|Warning|Parse)" "$WORK/php.log" | head -5
  FAILED=1
fi

say "Screenshots: $OUT ($(ls "$OUT"/*.png 2>/dev/null | wc -l) files)"
[ "$FAILED" -eq 0 ] && say "All pages passed" || echo -e "\033[1;31mSome pages failed\033[0m"
exit $FAILED
