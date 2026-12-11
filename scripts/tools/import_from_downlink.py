#!/usr/bin/env python3
"""Bring a Pi's weather station over from Raspberry-Downlink, once (docs/two_projects.md).

Until the split (Raspberry-Downlink v2.x) one project recorded the Meteors, the geostationary
dish and the amateur satellites. Raspberry-SatWX now does the weather part. On a Pi that ran
Raspberry-Downlink v2.x this moves the weather part over:

  import_from_downlink.py settings SATWX_HOME   step 2 of the install: the station's settings
                                                (config/settings.local.yml), when it has none yet
  import_from_downlink.py data SATWX_HOME       step 5: the Meteor and geostationary captures
                                                (database rows, pictures, recordings, daily maps,
                                                time-lapses, the station photo), then switches
                                                them off in Raspberry-Downlink

Each part runs once (a marker in db/); it prints what it did, nothing when there is nothing to do.
Raspberry-Downlink's database is copied to panel.db.before-satwx-<date> before it is changed.
"""
import datetime as dt
import glob
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys

import yaml

HOME = os.path.expanduser('~')
DL_HOME = os.path.join(HOME, 'raspberry-downlink')
DL_CONF = os.path.join(HOME, '.raspberry-downlink.conf')
SW_CONF = os.path.join(HOME, '.raspberry-satwx.conf')

# settings that belong to the weather station (copied); the rest stay with Raspberry-Downlink
WEATHER = re.compile(r'^(meteor_|geo_|daily_map|map_|capitals_map|enable_animation|animation_|'
                     r'annotation_|image_annotation|extend_for_annotation|flip_meteor|drop_dark|'
                     r'rain_images|channel_products|live_preview|produce_|use_device_string|'
                     r'receiver_type|rtltcp_address|sdrplay_licence|sdr_extra_options|test_)')
SHARED = {'latitude', 'longitude', 'altitude', 'lang_setting', 'station_title', 'ntp_server',
          'storage', 'ground_station_location', 'antenna_information', 'admin_username',
          'admin_password', 'lock_admin_page', 'web_passes_date_format', 'web_datetime_format',
          'discord_webhook', 'discord_images', 'discord_sky_track', 'days_to_schedule_passes',
          'keep_recordings', 'delete_oldest_n', 'delete_older_than_n', 'log_level',
          'select_best_overlapping_passes', 'update_check', 'space_weather', 'page_analytics',
          'live_log_public', 'maintenance_reboot', 'maintenance_hour', 'prune_disk_percent',
          'disable_wifi_power_mgmt', 'disable_at_mail', 'web_server_name'}


def conf(path):
    """KEY=value lines of a shell settings file."""
    out = {}
    try:
        for line in open(path):
            m = re.match(r'^([A-Z0-9_]+)=(.*)$', line.strip())
            if m:
                try:
                    v = shlex.split(m.group(2))
                    out[m.group(1)] = v[0] if v else ''
                except ValueError:
                    out[m.group(1)] = m.group(2)
    except OSError:
        pass
    return out


def load(path):
    try:
        return yaml.safe_load(open(path)) or {}
    except (OSError, yaml.YAMLError):
        return {}


def marker(satwx, part):
    return os.path.join(satwx, 'db', '.imported-from-downlink-' + part)


def downlink_there():
    return os.path.isfile(DL_CONF) and os.path.isdir(DL_HOME)


def nginx_ports():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import settings
    return settings


def do_settings(satwx):
    local = os.path.join(satwx, 'config', 'settings.local.yml')
    if os.path.exists(marker(satwx, 'settings')) or not downlink_there():
        return ''
    if os.path.exists(local):                 # this station was set up already
        open(marker(satwx, 'settings'), 'w').close()
        return ''
    # what that station ran with: its last merged settings (Raspberry-Downlink v1.0.0's own
    # settings.yml no longer has the weather ones), else its files as they are
    dl = load(os.path.join(DL_HOME, 'config', '.settings.merged.yml')) or \
        load(os.path.join(DL_HOME, 'config', 'settings.yml'))
    dl.update({k: v for k, v in load(os.path.join(DL_HOME, 'config', 'settings.local.yml')).items()
               if k not in dl or WEATHER.match(k) or k in SHARED})
    schema = load(os.path.join(satwx, 'config', 'settings_schema.json')).get('properties', {})
    out = {k: v for k, v in dl.items() if k in schema and (k in SHARED or WEATHER.match(k))}
    # its own web panel beside Raspberry-Downlink's: another port, and no HTTPS or tunnel of its
    # own yet (those are set up for one name and port per project: docs/two_projects.md)
    settings = nginx_ports()
    out['web_port'] = settings.other_ports(80)
    out['enable_non_tls'] = True
    out['tls_auto'] = False
    out['enable_tls'] = False
    out['cloudflare_tunnel'] = 'off'
    gains = ' '.join(e for e in str(dl.get('sdr_gains') or '').split()
                     if e.split('=')[0].lower() in ('meteor', 'lrit', 'geo') or re.match(r'^[0-9]', e))
    out['sdr_gains'] = gains
    old = os.umask(0o077)
    try:
        with open(local, 'w') as f:
            f.write('# from Raspberry-Downlink, at the split (%s)\n' % dt.date.today().isoformat())
            yaml.safe_dump(out, f, sort_keys=False, allow_unicode=True)
    finally:
        os.umask(old)
    open(marker(satwx, 'settings'), 'w').close()
    return '%d settings (web panel on port %d)' % (len(out), out['web_port'])


def move(src, dst):
    """Move every file under src into dst (same relative path); returns the number moved."""
    n = 0
    if not os.path.isdir(src):
        return 0
    for root, _, files in os.walk(src):
        for f in files:
            a = os.path.join(root, f)
            b = os.path.join(dst, os.path.relpath(a, src))
            os.makedirs(os.path.dirname(b), exist_ok=True)
            if not os.path.exists(b):
                shutil.move(a, b)
                n += 1
    shutil.rmtree(src, ignore_errors=True)
    return n


def columns(db, table):
    return [r[1] for r in db.execute('PRAGMA table_info(%s)' % table)]


def do_data(satwx):
    if os.path.exists(marker(satwx, 'data')) or not downlink_there():
        return ''
    dc, sc = conf(DL_CONF), conf(SW_CONF)
    dl_db = dc.get('DB_FILE') or os.path.join(DL_HOME, 'db', 'panel.db')
    sw_db = sc.get('DB_FILE') or os.path.join(satwx, 'db', 'panel.db')
    if not os.path.isfile(dl_db) or not os.path.isfile(sw_db):
        return ''
    shutil.copy2(dl_db, dl_db + '.before-satwx-' + dt.date.today().strftime('%Y%m%d'))

    src = sqlite3.connect(dl_db)
    dst = sqlite3.connect(sw_db)
    cd = columns(src, 'decoded_passes')
    cs = [c for c in columns(dst, 'decoded_passes') if c in cd]
    rows = src.execute('SELECT %s FROM decoded_passes WHERE sat_type < 3' % ','.join(cs)).fetchall()
    dst.executemany('INSERT OR IGNORE INTO decoded_passes (%s) VALUES (%s)' % (','.join(cs), ','.join('?' * len(cs))), rows)
    pd = columns(src, 'predict_passes')
    ps = [c for c in columns(dst, 'predict_passes') if c in pd]
    prow = src.execute("SELECT %s FROM predict_passes WHERE sat_name LIKE 'METEOR%%'" % ','.join(ps)).fetchall()
    dst.executemany('INSERT OR IGNORE INTO predict_passes (%s) VALUES (%s)' % (','.join(ps), ','.join('?' * len(ps))), prow)
    dst.commit()

    # the files: pictures, thumbnails, daily maps and time-lapses, recordings, products
    io_dl, io_sw = dc.get('IMAGE_OUTPUT', '/srv/images'), sc.get('IMAGE_OUTPUT', '/srv/satwx/images')
    au_dl = os.path.dirname(dc.get('METEOR_AUDIO_OUTPUT', '/srv/audio/meteor'))
    au_sw = os.path.dirname(sc.get('METEOR_AUDIO_OUTPUT', '/srv/satwx/audio/meteor'))
    n = 0
    for rel in ('meteor', 'geo', 'thumb/meteor', 'thumb/geo', 'daily/meteor'):
        n += move(os.path.join(io_dl, rel), os.path.join(io_sw, rel))
    n += move(os.path.join(au_dl, 'meteor'), os.path.join(au_sw, 'meteor'))
    photo = os.path.join(io_dl, 'station')
    if os.path.isdir(photo) and not os.path.isdir(os.path.join(io_sw, 'station')):
        shutil.copytree(photo, os.path.join(io_sw, 'station'))     # the About page's photo: both keep it
    for f in ('geoip.sqlite',):
        a = os.path.join(os.path.dirname(dl_db), f)
        if os.path.isfile(a) and not os.path.exists(os.path.join(os.path.dirname(sw_db), f)):
            shutil.copy2(a, os.path.join(os.path.dirname(sw_db), f))

    # Raspberry-Downlink stops recording them: its Meteor jobs and future Meteor passes go, its
    # weather rows (now here) too, and its settings say so for the next install and cron run
    now = int(dt.datetime.now().timestamp())
    try:
        jobs = subprocess.run(['atq'], capture_output=True, text=True).stdout.split('\n')
        for line in jobs:
            j = line.split()[0] if line.split() else ''
            if j and 'raspberry-downlink/scripts/receive_meteor.sh' in subprocess.run(['at', '-c', j], capture_output=True, text=True).stdout:
                subprocess.run(['atrm', j])
    except OSError:
        pass
    src.execute('DELETE FROM decoded_passes WHERE sat_type < 3')
    src.execute("DELETE FROM predict_passes WHERE sat_name LIKE 'METEOR%' AND pass_start > ?", (now,))
    src.commit()
    dl_local = os.path.join(DL_HOME, 'config', 'settings.local.yml')
    loc = load(dl_local)
    loc.update({'meteor_m2_3_schedule': False, 'meteor_m2_4_schedule': False, 'geo_sat': ''})
    old = os.umask(0o077)
    try:
        with open(dl_local, 'w') as f:
            yaml.safe_dump(loc, f, sort_keys=False, allow_unicode=True)
    finally:
        os.umask(old)
    try:
        text = open(DL_CONF).read()
        text = re.sub(r'^(METEOR_M2_[34]_SCHEDULE)=.*$', r'\1=false', text, flags=re.M)
        text = re.sub(r'^GEO_SAT=.*$', "GEO_SAT=''", text, flags=re.M)
        open(DL_CONF, 'w').write(text)
    except OSError:
        pass
    # its geostationary service (Raspberry-Downlink v2.21-v2.24): this project runs its own now
    subprocess.run(['sudo', '-n', 'systemctl', 'disable', '--now', 'rd1-geo'], capture_output=True)
    open(marker(satwx, 'data'), 'w').close()
    return '%d captures, %d passes, %d files moved; Meteor and the dish are off in Raspberry-Downlink' % (len(rows), len(prow), n)


def main(argv):
    if len(argv) != 3 or argv[1] not in ('settings', 'data'):
        print(__doc__)
        return 2
    out = (do_settings if argv[1] == 'settings' else do_data)(argv[2])
    if out:
        print(out)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
