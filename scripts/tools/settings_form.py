#!/usr/bin/env python3
#
# The web panel's settings page (Admin > Settings). Run as the station user by
# scripts/settings_web.sh, which www-data may start through sudo (030_sw1-www-data).
#
#   settings_form.py show    print the page's sections and this station's values as JSON
#   settings_form.py apply   read {"setting": "value as typed", ...} as JSON on stdin, check every
#                            value against config/settings_schema.json, save them to
#                            config/settings.local.yml (like settings.py set), refresh the merged
#                            file and write ~/.raspberry-satwx.conf and the web panel's Config.php
#                            again (render_config.py). Prints a JSON result.
#
# Settings that need the install (drivers, nginx, NTP, predict's location, ...) are saved, but the
# installed copies keep their old values until ./install_and_upgrade.sh runs: the old values wait
# in config/.settings.pending.yml, which the install deletes. The admin password, the admin user
# name, the admin lock and the Discord webhook are never shown or changed here (SSH only).

import json
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine                  # noqa: E402  (scripts/tools/machine.py)
import settings                 # noqa: E402  (scripts/tools/settings.py)
import render_config            # noqa: E402

PENDING = os.path.join(settings.REPO, 'config', '.settings.pending.yml')
MERGED = os.path.join(settings.REPO, 'config', '.settings.merged.yml')

# flags: a = advanced (folded), i = needs the install, r = reschedules the passes,
#        s = secret (only "set" / "not set"), l = locked (shown, changed over SSH only),
#        p = one row for both Meteors: the key is METEOR-M2 3's, METEOR-M2 4's (PAIRS) sits beside it
# (setting, flags, label, help)
FORM = [
  ('station', [
    ('station_title', '', 'Station name', 'Shown on every page, in the browser tab and in Discord posts.'),
    ('latitude', 'ir', 'Latitude', 'Decimal degrees, north positive. Used for the pass predictions and the maps.'),
    ('longitude', 'ir', 'Longitude', 'Decimal degrees, east positive.'),
    ('altitude', 'ir', 'Altitude', 'Metres above sea level.'),
    ('ground_station_location', '', 'Location on the images', 'Written in the label on every image (empty = left out).'),
    ('antenna_information', '', 'Antenna on the images', 'Written in the label on every image, e.g. QFH (empty = left out).'),
    ('lang_setting', '', 'Default language', 'The web panel\'s language for visitors who haven\'t picked one in the menu.'),
    ('ntp_server', 'i', 'NTP server', 'Time server for ntpsec, e.g. pool.ntp.org or a local stratum-1 server. Not used when the {machine} runs chrony or openntpd.'),
  ]),
  ('receiver', [
    ('receiver_type', 'i', 'Receiver', 'The SDR the Meteors are recorded with. The install sets up its drivers.'),
    ('rtltcp_address', '', 'rtl_tcp server', 'The computer running rtl_tcp, as host:port (port 1234 when left out), e.g. 192.168.1.196:1234.'),
    ('sdrplay_licence_accepted', 'i', 'SDRplay licence accepted', 'Needed for an SDRplay receiver: the install then downloads SDRplay\'s closed-source API.'),
    ('sdr_gains', 'r', 'Gain per receiver', 'WHICH=dB, space-separated: meteor (the Meteor dongle), lrit (the dish\'s dongle) or an RTL-SDR\'s serial; dB 0-49.6 or max. It wins over the Meteors\' and the dish\'s own gains. Admin > Reception > Gain sweep suggests values. Example: meteor=max. Empty = their own gains.'),
    ('sdr_extra_options', '', 'Extra SatDump options', 'Added to every capture, e.g. --amp (HackRF amplifier) or --lna_gain 20 (SDRplay LNA state).'),
    ('use_device_string', 'ar', 'Pick the SDR by serial', 'With several SDRs: the Meteor SDR settings name a serial number instead of an index. Picking a dongle from the Meteor list turns it on.'),
    ('test_gain', 'a', 'Test scripts: gain', 'Gain used by the scripts in scripts/testing.'),
    ('test_sdr_device_id', 'a', 'Test scripts: SDR index', 'SDR used by the scripts in scripts/testing.'),
    ('test_enable_bias_tee', 'a', 'Test scripts: bias tee', 'Bias tee for the scripts in scripts/testing.'),
    ('test_freq_offset', 'a', 'Test scripts: frequency offset', 'PPM correction for the scripts in scripts/testing.'),
  ]),
  ('meteor', [
    ('meteor_m2_3_schedule', 'rp', 'Record', 'Schedule the satellite\'s passes.'),
    ('meteor_m2_3_sdr_device_id', 'rp', 'SDR', 'Which RTL-SDR records it, by serial number. Another receiver type: its id.'),
    ('meteor_m2_3_gain', 'p', 'Gain', 'RTL-SDR 0-49.6 dB, Airspy 0-21, HackRF 0-102 dB, SDRplay IF gain 20-59, MiriSDR 0-100 dB; not used by the Airspy HF+. "Gain per receiver" (Receiver) wins when it names the Meteor dongle.'),
    ('meteor_m2_3_enable_bias_tee', 'p', 'Bias tee', 'Power an LNA through the antenna cable.'),
    ('meteor_m2_3_sat_min_elevation', 'rp', 'Minimum elevation', 'Passes whose highest point is lower than this (degrees) are not recorded.'),
    ('meteor_m2_3_sun_min_elevation', 'p', 'Day/night sun elevation', 'A pass counts as daytime when the sun is higher than this (degrees). Decides the image order, the thumbnail and the label style.'),
    ('select_best_overlapping_passes', 'r', 'Pick the best of overlapping passes', 'When the two satellites\' passes overlap, keep the higher one. Off: both stay and you delete one yourself.'),
    ('days_to_schedule_passes', 'r', 'Days to schedule', 'How many days ahead the passes are scheduled (today counts as 1).'),
    ('keep_recordings', '', 'Recordings to keep', 'The newest N recordings (.cadu frames) stay for download and re-processing (0 = none).'),
    ('keep_raw_recordings', '', 'Raw recordings to keep', 'All the RTL-SDR heard during the newest N passes and the newest N weak ones, so a weak pass can be decoded again from its page. About 1.8 GB each: for an SSD or a hard disk, not an SD card (0 = off).'),
    ('meteor_m2_3_freq_offset', 'ap', 'Frequency offset', 'PPM correction (RTL-SDR). Admin > Reception suggests a value from your passes.'),
    ('meteor_m2_3_schedule_sun_min_elevation', 'arp', 'Record only with the sun above', 'Degrees; -90 records day and night.'),
    ('meteor_m2_3_80k_interleaving', 'ap', '80k mode', 'Decode the 80 kbit/s interleaved signal instead of the usual 72k.'),
  ]),
  ('dish', [
    ('geo_sat', '', 'Satellite', 'A dish with its own 1.7 GHz LNA pointed at one of them receives its pictures all day (scripts/geo.sh list shows where each one is in your sky). Off = no dish.'),
    ('geo_mode', '', 'Broadcast', 'LRIT: a 60 cm to 1 m dish and any RTL-SDR; HRIT: a bigger dish, more and sharper pictures (GK-2A\'s needs 6 MS/s, not an RTL-SDR). A satellite with only one uses that.'),
    ('geo_receiver', '', 'Receiver', 'The dish\'s SDR. It must not be the Meteors\'.'),
    ('geo_rtltcp_address', '', 'rtl_tcp server', 'The computer running rtl_tcp for the dish, as host:port (port 1234 when left out). Not the Meteors\' server: rtl_tcp serves one at a time.'),
    ('geo_sdr_device', '', 'Dongle', 'Picked by its serial number from the RTL-SDRs on this {machine}. Automatic = the first one the Meteor dongle and Raspberry-Downlink don\'t use.'),
    ('geo_gain', '', 'Gain', 'dB, in the receiver\'s own range (RTL-SDR 0-49). "Gain per receiver" (Receiver) wins when it names lrit.'),
    ('geo_bias_tee', '', 'Bias tee', 'Power the LNA at the dish through the cable.'),
    ('geo_interval', '', 'Keep a picture set every', 'Minutes between the full-disk sets kept (0 = every one the satellite sends).'),
    ('geo_keep_days', '', 'Keep the pictures for', 'Days.'),
  ]),
  ('hrpt', [
    ('hrpt_sats', 'ri', 'Satellites', 'The full-resolution pictures of the polar satellites on 1.7 GHz, for a dish on a rotator with its own feed, LNA and receiver (docs/hrpt.md). Not yet tried on a real dish: please tell how it went. M2-4, METOP-B and METOP-C, separated by spaces. Empty = off.'),
    ('hrpt_receiver', 'ri', 'Receiver', 'The dish\'s SDR, not one the Meteors or the other dish use. An RTL-SDR takes the Meteors\' HRPT only: the MetOps need 4 MS/s or more.'),
    ('hrpt_sdr_device', '', 'Its serial number', 'Needed when another receiver of the same kind is plugged in. Empty = the only one, or the first RTL-SDR nothing else uses.'),
    ('hrpt_gain', 'r', 'Gain', 'In the receiver\'s own range: Airspy 0-21, RTL-SDR 0-49 dB, HackRF 0-102 dB, SDRplay 20-59 dB.'),
    ('hrpt_bias_tee', '', 'Bias tee', 'Power the LNA at the dish through the cable.'),
    ('hrpt_min_elevation', 'r', 'Lowest pass', 'Degrees: only passes that climb at least this high.'),
    ('hrpt_start_elevation', 'r', 'Record above', 'Degrees: a pass is recorded and followed while the satellite is higher than this.'),
    ('hrpt_aim_step', 'a', 'Move the dish every', 'Degrees the satellite moves before the rotator is told again. A dish of 1 m sees about 12 degrees of sky at 1.7 GHz, one of 2 m about 6: a tenth of that is plenty.'),
    ('hrpt_aim_ahead', 'a', 'Aim ahead by', 'Seconds: the rotator is sent to where the satellite will be then, to make up for the time it takes to move.'),
    ('hrpt_keep_frames', '', 'Frames to keep', 'The decoded frames (.cadu, 50 to 200 MB each) of the newest N passes, to process again with SatDump (0 = none).'),
  ]),
  ('images', [
    ('meteor_daytime_enhancements', '', 'Daytime image order', 'SatDump image names shown first on a daytime capture\'s page, space-separated. Others follow.'),
    ('meteor_nighttime_enhancements', '', 'Night-time image order', 'The same for night-time passes.'),
    ('meteor_daytime_thumbnail', '', 'Daytime thumbnail', 'Image names tried in order for a daytime capture\'s card.'),
    ('meteor_nighttime_thumbnail', '', 'Night-time thumbnail', 'Image names tried in order for a night-time capture\'s card.'),
    ('channel_products', '', 'Channel images', 'A sharper natural colour, snow and ice, cloud phase and vegetation greenness from the channels a pass sends (they need channel 3, 1.7 um). Relative to each pass, not calibrated.'),
    ('rain_images', 'i', 'Rain images', 'Rain likelihood from cloud-top temperature when the satellite sends calibration (it doesn\'t at the moment), and for night passes a relative "Coldest cloud tops" image. Estimates, not measurements.'),
    ('enhance_images', '', 'Enhance the pictures', 'Brings back the detail in thick cloud, leaves parts that were not received dark instead of cloud-like, brightens dark land and sharpens lightly. The single-channel pictures stay as received. For new passes.'),
    ('drop_dark_images', '', 'Drop images without a picture', 'Delete the images made from an empty channel: at night the sunlight channels 1-3 make white or yellow images. The pictures are checked, so dawn and dusk passes keep theirs.'),
    ('flip_meteor_image', '', 'Turn northbound passes', 'Rotate the images of northbound passes so north is up.'),
    ('meteor_jpg_image_quality', '', 'JPEG quality', '0-100.'),
    ('produce_spectrogram', '', 'Spectrogram', 'A waterfall of each pass with SNR, decoder lock and elevation.'),
    ('produce_polar_direction_graph', '', 'Sky track graph', 'The pass drawn on the sky.'),
    ('produce_polar_az_el_graph', '', 'Elevation & azimuth graph', 'Elevation and azimuth over the pass.'),
    ('live_preview', '', 'Live picture', 'While a pass records, show what has been decoded so far (needs 4 CPU cores).'),
  ]),
  ('label', [
    ('annotation_style', '', 'Label style', 'Automatic is light by day and dark at night; Clear has no panel, only outlined text.'),
    ('annotation_transparency', '', 'Panel transparency', '0 (solid) to 100 (invisible) %; the text stays solid.'),
    ('annotation_background', '', 'Panel colour', '#rrggbb, empty = the style\'s.'),
    ('annotation_text_colour', '', 'Text colour', '#rrggbb, empty = the style\'s.'),
    ('annotation_border_colour', '', 'Border colour', '#rrggbb, empty = the style\'s.'),
    ('annotation_width_percent', '', 'Label width', 'Percent of the image width (0 = as drawn).'),
    ('image_annotation_location', '', 'Label position', 'Where on the image the label goes.'),
    ('extend_for_annotation', '', 'Black band for the label', 'Add a black band above or below the image for the label instead of covering the picture (not with the left, middle or right positions).'),
  ]),
  ('maps', [
    ('daily_map', '', 'Daily map', 'Every pass of a day on one map of the region (Daily map page).'),
    ('map_projection', '', 'Map projection', 'Daily maps and time-lapse. GIS: Lambert conic with a grid, white coasts, orange borders, yellow capitals and the station, like the capitals map; Equal Earth keeps every area\'s true size; equirectangular is SatDump\'s plain grid.'),
    ('enable_animation', '', 'Time-lapse', 'A time-lapse of each day\'s passes on the Daily map page.'),
    ('animation_area', '', 'Time-lapse area', '"west east south north" in degrees.'),
    ('map_capitals', 'i', 'Capital cities', 'Write capitals (in green) on the projected images and the daily map.'),
    ('capitals_map', '', 'Capitals map', 'A picture for every pass: the whole pass, north up, with the borders and the capital cities.'),
    ('geo_exports', '', 'Map files (GeoTIFF, KMZ)', 'Every pass with a map also as a GeoTIFF for QGIS and other GIS programs and a KMZ for Google Earth (latitude/longitude, WGS 84), a few MB a pass. Made from the capitals map.'),
    ('capitals_map_style', '', 'Capitals map look', 'GIS: Lambert conic map with a grid, white coasts, orange borders, yellow capitals and the station as a red cross; classic: north-up map cropped to the pass, capitals in green.'),
    ('capitals_map_area', 'a', 'Capitals map area', 'Empty: the whole pass. Or a fixed area as "west east south north" in degrees.'),
  ]),
  ('web', [
    ('web_passes_date_format', '', 'Date format', 'PHP date format, e.g. d/m/Y.'),
    ('web_datetime_format', '', 'Date and time format', 'PHP date format, e.g. d/m/Y H:i:s.'),
    ('web_server_name', 'i', 'Server name', 'The station\'s host name (DNS name or IP), used for the TLS certificate.'),
    ('enable_non_tls', 'i', 'Plain HTTP', 'Serve the web panel over HTTP.'),
    ('web_port', 'i', 'HTTP port', 'The port the web panel listens on.'),
    ('enable_tls', 'i', 'HTTPS', 'Serve the web panel over HTTPS with your own certificate (see docs/tls_webserver.md).'),
    ('tls_auto', 'i', 'HTTPS done for you', 'Get and renew a free Let\'s Encrypt certificate for the server name (a DuckDNS name) through DuckDNS; turning it on accepts Let\'s Encrypt\'s subscriber agreement.'),
    ('web_tls_port', 'i', 'HTTPS port', 'The port for HTTPS.'),
    ('letsencrypt_email', 'i', 'E-mail for Let\'s Encrypt', 'Your address for the Let\'s Encrypt account.'),
    ('duckdns_token', 's', 'DuckDNS token', 'Set with the setup questions (./install_and_upgrade.sh).'),
    ('tls_public_port', 'i', 'HTTPS port seen from the internet', 'When the router forwards another port to the HTTPS port (0 = the same). Admin pages on plain HTTP redirect there.'),
    ('cloudflare_tunnel', 'i', 'Cloudflare Tunnel', 'Hide the station\'s IP address: visitors come through Cloudflare and no router port has to be open. Quick: a free random *.trycloudflare.com address that changes each time the tunnel starts (for trying it); named: your own hostname on a domain in your Cloudflare account (needs the tunnel\'s token, set with the setup questions). Cloudflare serves HTTPS and sees the pages\' traffic.'),
    ('cloudflare_hostname', 'i', 'Cloudflare hostname', 'The named tunnel\'s public hostname, e.g. station.example.com; its route to http://localhost and the web port is set in Cloudflare\'s dashboard.'),
    ('cloudflare_token', 's', 'Cloudflare tunnel token', 'Set with the setup questions (./install_and_upgrade.sh).'),
    ('lock_admin_page', 'l', 'Admin sign-in', 'Ask for the user name and password on the admin pages.'),
    ('admin_username', 'l', 'Admin user name', ''),
    ('admin_password', 's', 'Admin password', ''),
  ]),
  ('discord', [
    ('discord_webhook', 's', 'Webhook', 'Empty = no posts.'),
    ('discord_site_url', '', 'Web panel address', 'The web panel as seen from the internet, for a link to each capture (empty = no link).'),
    ('discord_images', '', 'Images per post', '0-9.'),
    ('discord_sky_track', '', 'Post the sky track', 'Add the sky track graph to each post.'),
    ('discord_alerts', '', 'Station alerts', 'A message when the station needs a look (failed passes, a signal weaker than usual, a missing receiver, a full disk, a hot {machine}, old orbits) and when it is fine again.'),
    ('discord_weekly', '', 'Weekly summary', 'On Monday morning: the last seven days\' passes, how many made pictures, the average quality and the best picture.'),
  ]),
  ('rotator', [
    ('rotator_enable', 'r', 'Point the antenna', 'Turn the rotator to each pass a little before it starts, follow the satellite, then park. Admin > Rotator moves it by hand.'),
    ('rotator_sats', 'r', 'Satellites that use it', 'Empty = both Meteors, or with an HRPT dish only its satellites. Or METEOR-M2-3 or METEOR-M2-4: the other one records without turning the antenna, and never takes the rotator from another pass.'),
    ('rotator_host', '', 'rotctld address', 'The computer Hamlib\'s rotctld runs on: 127.0.0.1 when the rotator is plugged into this {machine}, else that computer\'s address.'),
    ('rotator_port', '', 'rotctld port', 'Usually 4533.'),
    ('rotator_model', 'i', 'Rotator plugged in here', 'Its Hamlib model number (rotctl -l lists them; 1 = a dummy for testing): the install then runs rotctld on this {machine} for both projects. 0 = none plugged in here.'),
    ('rotator_device', 'ia', 'Serial port', 'Where the rotator\'s controller is plugged in, e.g. /dev/ttyUSB0 (a /dev/serial/by-id/... name keeps working after a replug).'),
    ('rotator_speed', 'ia', 'Serial speed', 'Baud; the controller\'s manual gives it (SPID 600/1200 often 600: pick 1200 and check).'),
    ('rotator_az_min', 'a', 'Azimuth from', 'The rotator\'s own lowest azimuth, in its degrees (0, or below 0 for one with overlap).'),
    ('rotator_az_max', 'a', 'Azimuth to', 'Its highest azimuth: 360, or up to 540 with overlap (no swing when a pass crosses its stop).'),
    ('rotator_el_max', 'a', 'Elevation up to', '90; 180 if it can tip over the top: then a pass across its stop is followed upside down instead of swinging round.'),
    ('rotator_az_offset', 'a', 'Azimuth correction', 'Degrees added to every azimuth, when the rotator\'s 0 doesn\'t point at true north.'),
    ('rotator_el_offset', 'a', 'Elevation correction', 'Degrees added to every elevation, when the rotator\'s 0 isn\'t the horizon. Admin > Rotator can point at the sun to check both.'),
    ('rotator_park', '', 'Park position', 'Azimuth and elevation to rest at, e.g. "0 0", or "0 90" to point straight up.'),
    ('rotator_park_after', '', 'Park after each pass', 'Unless this project\'s next pass starts within five minutes.'),
    ('rotator_lead', 'r', 'Point early by', 'Seconds before a pass starts: time to turn to where it rises.'),
    ('rotator_tolerance', 'a', 'Move every', 'Degrees the satellite moves before the rotator is told again: less wear, a little less precise.'),
    ('rotator_peer', '', 'Raspberry-Downlink', 'Its web panel\'s address (e.g. http://192.168.1.20 or http://127.0.0.1:8080 on this {machine}), when it uses the same rotator: the higher pass gets it. Empty = not shared.'),
  ]),
  ('housekeeping', [
    ('delete_older_than_n', '', 'Delete captures older than', 'Days (0 = keep).'),
    ('delete_oldest_n', '', 'Delete the oldest N captures', 'On each clean-up run (0 = none).'),
    ('prune_disk_percent', '', 'Delete when the disk is fuller than', 'Percent (0 = never): the oldest captures go first, hourly.'),
    ('backup_dir', '', 'Backup folder', 'A mounted USB stick or network share for a nightly backup (empty = none).'),
    ('backup_keep', '', 'Backups kept', 'The newest N backups stay.'),
    ('backup_images_days', '', 'Pictures in a backup', 'Days of pictures in each backup (0 = database and settings only).'),
    ('maintenance_reboot', '', 'Reboot now and then', 'Once the {machine} has been up that long, it reboots in a gap between passes (20 minutes with no pass, capture or install).'),
    ('maintenance_hour', '', 'Reboot from (hour)', 'Local hour from which that reboot may happen; it waits up to six hours for a gap.'),
    ('update_check', '', 'Update check', 'Look for a newer Raspberry-SatWX on GitHub once a day (it never updates by itself).'),
    ('live_log_public', '', 'Live log for everyone', 'Let anyone read the Live log page (/log). Off: only after signing in to Admin; the Home tab\'s station status stays public.'),
    ('image_likes', '', 'Likes on pictures', 'Visitors can like each picture of a capture, once per browser (a random cookie; only a hash of it is kept). Totals show on the Captures and Best-of cards.'),
    ('page_analytics', '', 'Page analytics', 'Count the public pages\' views for Admin > Analytics, in the station\'s own database: no addresses kept, nothing sent anywhere.'),
    ('space_weather', '', 'Space weather', 'Fetch the planetary K index from NOAA SWPC (services.swpc.noaa.gov) once an hour for the Home tab.'),
    ('log_level', '', 'Log level', 'How much the scripts write to the Live log.'),
    ('storage', 'i', 'The {machine} runs from', 'SD card: decode on a RAM disk to spare the card; SSD: no RAM disk.'),
    ('disable_wifi_power_mgmt', 'i', 'Wi-Fi power saving off', 'Keep wlan0 awake (needs a reboot after the install).'),
    ('disable_at_mail', 'a', 'No mail from at', 'Don\'t let the scheduled captures send local mail.'),
  ]),
]

# a "p" row's METEOR-M2 4 setting, and the two columns' names
PAIRS = {k: k.replace('meteor_m2_3_', 'meteor_m2_4_') for _, items in FORM for k, f, _, _ in items if 'p' in f}
PAIR_NAMES = ['METEOR-M2 3', 'METEOR-M2 4']

# settings that only matter when another one says so: (that setting, the values that switch it on;
# None = any value but off, false, 0 or empty). The page greys them out otherwise.
WHEN = {
  'rotator_device': ('rotator_model', None), 'rotator_speed': ('rotator_model', None),
  'rtltcp_address': ('receiver_type', ['rtltcp']),
  'sdrplay_licence_accepted': ('receiver_type', ['sdrplay']),
  'geo_mode': ('geo_sat', None), 'geo_receiver': ('geo_sat', None), 'geo_sdr_device': ('geo_receiver', ['rtlsdr', 'airspy_mini', 'airspy_r2', 'hackrf', 'sdrplay', 'mirisdr']),
  'geo_rtltcp_address': ('geo_receiver', ['rtltcp']),
  'geo_gain': ('geo_sat', None), 'geo_bias_tee': ('geo_sat', None), 'geo_interval': ('geo_sat', None),
  'geo_keep_days': ('geo_sat', None),
  **{'hrpt_' + k: ('hrpt_sats', None) for k in ('receiver', 'sdr_device', 'gain', 'bias_tee', 'min_elevation', 'start_elevation', 'aim_step', 'aim_ahead', 'keep_frames')},
  'map_projection': ('daily_map', None),
  'enable_animation': ('daily_map', None),
  'animation_area': ('enable_animation', None),
  'capitals_map_style': ('capitals_map', None), 'geo_exports': ('capitals_map', None), 'capitals_map_area': ('capitals_map', None),
  'web_port': ('enable_non_tls', None),
  'letsencrypt_email': ('tls_auto', None), 'duckdns_token': ('tls_auto', None), 'tls_public_port': ('tls_auto', None),
  'cloudflare_hostname': ('cloudflare_tunnel', ['named']), 'cloudflare_token': ('cloudflare_tunnel', ['named']),
  'admin_username': ('lock_admin_page', None), 'admin_password': ('lock_admin_page', None),
  'discord_site_url': ('discord_webhook', None), 'discord_images': ('discord_webhook', None),
  'discord_sky_track': ('discord_webhook', None),
  'discord_weekly': ('discord_webhook', None),
  'backup_keep': ('backup_dir', None), 'backup_images_days': ('backup_dir', None),
  'maintenance_hour': ('maintenance_reboot', ['daily', 'weekly', 'monthly']),
}

# readable names for the drop-downs' values (the value itself is saved)
CHOICES = {
  'lang_setting': {'en': 'English', 'de': 'Deutsch', 'fr': 'Français', 'it': 'Italiano', 'es': 'Español',
                   'gr': 'Ελληνικά', 'cn': '中文', 'hi': 'हिन्दी', 'ar': 'العربية'},
  'receiver_type': {'rtlsdr': 'RTL-SDR', 'airspy_mini': 'Airspy Mini', 'airspy_r2': 'Airspy R2',
                    'airspy_hf_plus_discovery': 'Airspy HF+ Discovery', 'hackrf': 'HackRF One',
                    'sdrplay': 'SDRplay (RSP1A, RSPdx, ...)', 'mirisdr': 'MiriSDR (MSi2500)',
                    'rtltcp': 'rtl_tcp (an RTL-SDR on another computer)'},
  'geo_receiver': {'rtlsdr': 'RTL-SDR', 'airspy_mini': 'Airspy Mini', 'airspy_r2': 'Airspy R2',
                   'hackrf': 'HackRF One', 'sdrplay': 'SDRplay', 'mirisdr': 'MiriSDR',
                   'rtltcp': 'rtl_tcp (an RTL-SDR on another computer)'},
  'hrpt_receiver': {'airspy_mini': 'Airspy Mini', 'airspy_r2': 'Airspy R2', 'hackrf': 'HackRF One',
                    'sdrplay': 'SDRplay', 'mirisdr': 'MiriSDR', 'rtlsdr': 'RTL-SDR (Meteors only)'},
  'geo_mode': {'lrit': 'LRIT (small dish)', 'hrit': 'HRIT (bigger dish)'},
  'map_projection': {'gis': 'GIS (Lambert conic)', 'equal_earth': 'Equal Earth', 'equirectangular': 'Equirectangular'},
  'capitals_map_style': {'gis': 'GIS (Lambert conic)', 'classic': 'Classic (north up)'},
  'annotation_style': {'light': 'Light', 'dark': 'Dark', 'auto': 'Automatic (light by day, dark at night)',
                       'white': 'White', 'black': 'Black', 'clear': 'Clear (outlined text)'},
  'image_annotation_location': {'NorthWest': 'Top left', 'North': 'Top', 'NorthEast': 'Top right',
                                'West': 'Left', 'Center': 'Middle', 'East': 'Right',
                                'SouthWest': 'Bottom left', 'South': 'Bottom', 'SouthEast': 'Bottom right'},
  'log_level': {'DEBUG': 'Debug (everything)', 'INFO': 'Info', 'WARN': 'Warnings', 'ERROR': 'Errors only'},
  'storage': {'sd': 'SD card', 'ssd': 'SSD or USB disk'},
  'maintenance_reboot': {'never': 'Never', 'daily': 'Daily', 'weekly': 'Weekly', 'monthly': 'Monthly'},
  'cloudflare_tunnel': {'off': 'Off', 'quick': 'Quick (random address)', 'named': 'Named (your hostname)'},
}


def geo_choices():
    """The geostationary satellites for geo_sat's drop-down ('' = off)."""
    try:
        import geo_sats
        names = list(geo_sats.SATS)
    except Exception:
        return None
    return dict([('', 'Off (no dish)')] + [(n, n) for n in names])


FORM = [(sec, [(k, fl, machine.fill(lb), machine.fill(hp)) for k, fl, lb, hp in items]) for sec, items in FORM]
META = {key: (flags, label, hint) for _, items in FORM for key, flags, label, hint in items}
META.update({PAIRS[k]: META[k] for k in PAIRS})


def flag(key, f):
    return f in META[key][0]


def load_pending():
    return settings.load(PENDING)


def save_yaml(path, data, header):
    old = os.umask(0o077)
    try:
        with open(path, 'w') as f:
            f.write(header)
            yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
    finally:
        os.umask(old)


def show():
    with open(settings.SCHEMA) as f:
        props = json.load(f)['properties']
    data = settings.merged()
    pending = load_pending()
    choices = dict(CHOICES, geo_sat=geo_choices())

    def row_for(key, flags, label, hint):
        p = props.get(key, {})
        row = {'key': key, 'label': label, 'help': hint, 'type': p.get('type', 'string'),
               'advanced': 'a' in flags, 'install': 'i' in flags, 'reschedule': 'r' in flags,
               'pending': key in pending}
        for k in ('enum', 'minimum', 'maximum', 'pattern'):
            if k in p:
                row[k] = p[k]
        if choices.get(key):
            row['labels'] = choices[key]
            if 'enum' not in row:
                row['enum'] = list(choices[key])
        if key in WHEN:
            on, values = WHEN[key]
            row['when'] = {'key': on, 'values': values}
            if 's' in META[on][0]:          # a secret decides: the page can't see it, so say now
                row['when']['now'] = bool(data.get(on))
        if 's' in flags:
            row['secret'] = True
            row['set'] = bool(data.get(key))
        else:
            row['value'] = data.get(key)
            row['locked'] = 'l' in flags
        return row

    out = []
    for section, items in FORM:
        rows = []
        for key, flags, label, hint in items:
            row = row_for(key, flags, label, hint)
            rows.append(row)
            if 'p' in flags:
                row['pair'] = PAIRS[key]
                row['pair_names'] = PAIR_NAMES
                mate = row_for(PAIRS[key], flags, label, hint)
                mate['mate'] = True
                rows.append(mate)
        out.append({'id': section, 'settings': rows})
    print(json.dumps({'sections': out}, ensure_ascii=False))


def apply():
    try:
        changes = json.loads(sys.stdin.read(200000) or '{}')
    except ValueError:
        changes = None
    if not isinstance(changes, dict):
        print(json.dumps({'ok': False, 'errors': {'': 'bad request'}}))
        return 1
    errors, values = {}, {}
    for key, raw in changes.items():
        if key not in META or flag(key, 's') or flag(key, 'l'):
            errors[key] = 'can\'t be changed here'
            continue
        raw = '' if raw is None else str(raw)
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            errors[key] = 'line breaks and control characters are not allowed'
            continue
        try:
            values[key] = settings.check_value(key, raw)
        except ValueError as e:
            errors[key] = str(e)
    if errors:
        print(json.dumps({'ok': False, 'errors': errors}, ensure_ascii=False))
        return 1

    data = settings.merged()
    changed = {k: v for k, v in values.items() if data.get(k) != v}
    pending = load_pending()
    if changed:
        # settings the install applies: the installed copies keep the old value meanwhile
        for key, value in changed.items():
            if flag(key, 'i'):
                if key not in pending:
                    pending[key] = data.get(key)
                elif pending[key] == value:
                    del pending[key]          # back to what is installed
        answers = settings.load(settings.LOCAL)
        answers.update(changed)
        settings.save_local(answers)
        settings.write_merged(MERGED)
        if pending:
            save_yaml(PENDING, pending, '# Installed values of settings changed on the web panel\'s settings page;\n'
                                        '# ./install_and_upgrade.sh applies the new ones and deletes this file.\n')
        elif os.path.exists(PENDING):
            os.remove(PENDING)
        live = settings.merged()
        live.update(pending)
        render_config.write_all(live)
    print(json.dumps({'ok': True, 'saved': sorted(changed),
                      'install': sorted(k for k in changed if flag(k, 'i')),
                      'pending': sorted(pending),
                      'reschedule': any(flag(k, 'r') and k not in pending for k in changed)},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'show':
        show()
    elif cmd == 'apply':
        sys.exit(apply())
    else:
        sys.exit('Usage: settings_form.py show | apply < changes.json')
