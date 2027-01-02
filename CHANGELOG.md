# Changelog

All notable changes to Raspberry-SatWX. Releases are `## Raspberry-SatWX vX (date)`.

## Raspberry-SatWX v1.22.0 (2027-01-02)

- **The recording button opens the pass.** During a pass, Home names the satellite being recorded and the button opens its live view.
  With Raspberry-Downlink on the same computer, a pass it records has a button too, which opens it on that project's web panel.
  The Live log's "Recording" label and the "Now" in Admin link the same way ([how](docs/two_projects.md)).

## Raspberry-SatWX v1.21.0 (2027-01-02)

- **The station at a glance in Admin:** a strip at the top of its first page says in green, orange or red whether the station is
  fine, with the receiver, the last signal, the disk space and the next pass, and lists what needs attention with a link to it.
- **A way to the admin panel from every page:** a small "Admin" link in the footer opens it, or its sign-in page when you are signed out.

## Raspberry-SatWX v1.20.0 (2027-01-02)

- **Clearer pictures** (`enhance_images`, on; docs/picture_enhancements.md). In MSA, thick cloud shows its shape again, taken
  from channels 1 and 2, where it used to be plain white; large dark land areas are brighter.
- **Missing data no longer looks like weather.** Parts of a pass that were not received are left dark in the colour and infrared
  pictures; MCIR and 3.9 um showed them as thick cloud, MSA as clear sky. An end of a pass with hardly anything received is cut off.
- Colour pictures are lightly sharpened. The single-channel pictures keep their received values.

## Raspberry-SatWX v1.19.1 (2027-01-01)

- Fixed: when CelesTrak can't be reached, a backup source could send an orbit dated days ahead, and no passes were
  scheduled from it. Such an orbit is now skipped and the next source is asked. One saved earlier is downloaded again.
- With HRPT on, a backup source that lacks one of its satellites no longer stops the search at the first source.

## Raspberry-SatWX v1.19.0 (2027-01-01)

### Added
- **HRPT with a tracking dish:** MetOp-B, MetOp-C and METEOR-M2 4 in full resolution on 1.7 GHz, with a dish on the
  antenna rotator and a receiver of its own, beside the Meteors on 137 MHz. Passes are scheduled, followed, recorded and
  decoded by themselves, with every composite, the map with capitals, GeoTIFF and KMZ
  ([how](docs/hrpt.md)). Off until `hrpt_sats` names a satellite.
  **Not yet tried on a real dish:** it was tested with simulated signals. Reports are welcome.
- **Rotator:** an elevation correction, a **Sun** button to check the aim, and the measured aiming error during a pass and
  in the log. A dish's narrow beam is followed twice a second and a little ahead.
- The Satellites map shows the MetOps when they are received.

### Changed
- The install sets up the drivers of a dish's receiver too (geostationary or HRPT), not only the Meteors'.

### Fixed
- The live decode panel showed a nonsense number for the RS corrections (such as -205026752) until the decoder locked.
- On the Satellites page, passes that are not scheduled were too faint to read.

## Raspberry-SatWX v1.18.0 (2027-01-01)

### Added
- **Five colour themes:** Solarized Light, Nord, Dracula, Gruvbox and **Neon**, which is true black for OLED screens
  with glowing neon lines. They are in the new palette menu at the top right, beside Light, Dark and "As the device"
  (the look so far, and still the default). Each browser remembers its own choice; the live map follows it too.

### Changed
- Small text everywhere is easier to read: every page was measured in every theme, on phone, tablet and computer
  sizes, and faint greys, the menu's words, the log's times and some buttons got more contrast.

### Fixed
- **Translations:** 113 texts had been English in the other eight languages since v1.1.0 (the Passes page, the live log, the
  map's buttons, the picture viewer). They are back, and a test now keeps them.
- Admin > Settings on a phone: the install command ran off the edge of its box. It now shows in full, and one tap
  selects all of it. The message after saving a single setting reads right.
- On a phone: dates over the elevation in Admin > Captures, chart and drawing labels too small to read, the map's legend
  under its buttons, tables wider than the screen in Admin > Reception and Security.
- On a tablet, the Admin tabs made the page wider than the screen.
- In Arabic: the last menu icon was cut, and the switches in Admin > Settings were hard to tap.
- A page opened while a pass was being written could show "database is locked".

## Raspberry-SatWX v1.17.0 (2027-01-01)

### Added
- **Decode a weak pass again.** With `keep_raw_recordings` the station keeps everything the RTL-SDR heard during
  the newest passes and the newest weak ones. **Decode again** on a pass's page (signed in to Admin), or
  `scripts/redecode_meteor.sh`, takes out the steady interference lines, tries other decoder settings and, when
  that gives more, replaces the pictures ([how](docs/raw_recordings.md)). About 1.8 GB a pass: for an SSD
  or a hard disk, and off on a new station.
- **An alert when the signal weakens:** the last 6 Meteor passes against the station's own earlier passes of the
  same height. On Home, and on Discord when alerts are on.

### Changed
- **The web panel needs no other site.** Bootstrap, jQuery, the icons and the map scripts come from the station
  itself, so the pages look right without internet and visitors' browsers ask nobody else for them.
- Re-processing a pass keeps its link and its likes.

## Raspberry-SatWX v1.16.0 (2027-01-01)

### Added
- **The satellite's own faults are told apart from the station's.** METEOR-M2 3 sent a bare carrier without
  any data on its passes of 26 to 28 December, and the site called it *Signal too weak*. Each pass's spectrum
  is now checked for it: the Captures and Passes pages say *The satellite sent no data*, Home has a note while
  it lasts, and such a pass no longer counts in Statistics, the expected quality or the alerts. The update
  looks through the weak passes of the last 60 days once.
- An address or a pass that isn't there gets a page that says so, in the visitor's language, with the right
  status (404). `robots.txt` keeps search engines out of Admin and the log.

### Fixed
- The link to a pass that was deleted gave *502 Bad Gateway*.
- The spectrogram's *decoder locked* time was twice the real one.
- On a system set to German, Czech or another language with a decimal comma, numbers such as a gain of 49,6
  could not be saved, and the list of scheduled passes could not be read back (found in Raspberry-Downlink by Boubik).

## Raspberry-SatWX v1.15.1 (2026-12-31)

### Fixed
- **The install where sudo asks for a password.** It stopped at Ansible with *sudo: a password is
  required* (Debian on a PC or in WSL; Raspberry Pi OS usually doesn't ask). It now asks for the password once, at the
  start, and hands it to Ansible without writing it anywhere. Where sudo needs no password nothing changes.

## Raspberry-SatWX v1.15.0 (2026-12-31)

### Added
- **The geostationary dish can use an RTL-SDR on another computer, through `rtl_tcp`** (issue #2), as the
  Meteors already could: *Receiver* and *rtl_tcp server* in Admin > Settings, Geostationary dish
  (`geo_receiver: rtltcp`, `geo_rtltcp_address`). LRIT and HRIT, except GK-2A's HRIT. It needs a server
  of its own, not the Meteors'. When the server or the network stops, the station says so and connects
  again by itself ([how](docs/geostationary.md#an-rtl-sdr-at-the-dish-rtl_tcp)).

### Changed
- Admin > Settings greys out a setting also when the one it depends on is itself switched off.

## Raspberry-SatWX v1.14.0 (2026-12-31)

### Changed
- **The antenna rotator follows both passes when they overlap only briefly.** Two passes in a row that
  share less than a minute no longer compete: the rotator follows the first to its end, then turns to
  the second. Longer overlaps still go to the higher pass. Admin > Rotator says *Follows it once … is
  over*. When the rotator is shared with Raspberry-Downlink, this needs its v1.18.0; with an older one
  the higher pass gets the rotator, as before.

## Raspberry-SatWX v1.13.0 (2026-12-24)

### Added
- **Choose which satellites use the antenna rotator** (asked for in Raspberry-Downlink's issue #13):
  *Satellites that use it* in Admin > Settings, *Antenna rotator*. Empty = both Meteors, as before. A
  satellite left off records without turning the antenna and never takes the rotator from another
  pass, of either project; Admin > Rotator says so in its list.

### Fixed
- **After a boot the schedule waits for the right time.** A computer without a clock battery, such as
  a Raspberry Pi 4, starts at the time it was switched off, so its passes could be scheduled for days
  gone by. Scheduling now waits, up to ten minutes, until the time is set from the network.

### Documentation
- Every page brought up to date with this version: the user guide covers the timeline, comparing
  pictures, passes left off the daily maps and the rotator; the list of what the install changes has
  the rotator service and `station-update`; the troubleshooting page no longer describes tools the
  station stopped using; version numbers from before the split from Raspberry-Downlink are gone.
- New screenshots, with the Timeline, Best of, Statistics and Rotator pages added.

## Raspberry-SatWX v1.12.1 (2026-12-24)

### Fixed
- **The Daily page says which passes are missing from the maps, and why.** A pass whose picture
  lines carry wrong times can't be placed on a map, so it was left off without a word (24/12: a
  METEOR-M2 3 pass whose lines said 2175 and 2023: the satellite's own clock was wrong). The day now
  lists such passes under its maps, linked to their captures, with the reason: the satellite's clock
  was wrong, SatDump couldn't place it, or the map's channels weren't sent.
- **The log names the cause:** "METEOR-M2 3's own clock was wrong this pass: its picture lines say
  ..., the pass was ...", instead of "line times are hours away from the pass".
- **"1 passes"** on the Daily cards is now "1 pass".
- **No sideways scrolling between phone and desktop width** (576-1080 px): the menu's seven labels,
  the clocks and the language menu didn't fit, so the menu shows its icons there, as on phones.

## Raspberry-SatWX v1.12.0 (2026-12-24)

### Added
- **Antenna rotator.** With a rotator that Hamlib's rotctld drives (SPID, Yaesu GS-232, K3NG and
  many more), the station points the antenna at every pass: it turns to where the satellite rises
  a minute before the pass, follows it, and parks afterwards. A pass across the rotator's stop is
  followed without a swing when it has overlap or can tip over the top. Settings in Admin >
  Settings, *Antenna rotator*; with *Rotator plugged in here* the install runs rotctld on this
  computer. See docs/rotator.md.
- **One rotator for both projects.** Raspberry-Downlink can use the same rotator, on this computer or another:
  each web panel lists its coming passes at `/rotator/plan`, and when passes overlap the higher
  one gets the rotator. Both stations work that out on their own, so they always agree.
- **Admin > Rotator:** where the antenna points, a sky to click for a direction, Point, Park and
  Stop, and the coming passes of both projects with the ones it will follow.
- **On the Passes page,** while it follows a pass: a small sky with the pass, the satellite and
  where the antenna points.

## Raspberry-SatWX v1.11.0 (2026-12-24)

### Added
- **All the pictures of a pass in one download:** "All pictures .zip" on a capture's page gives
  every picture and graph of the pass in one zip file, made as it downloads (nothing is stored).
- **Share** on a capture's page: the phone's share menu, or on a computer the link is copied.
- **The newest good picture at a fixed address**, for another website, a dashboard or a smart
  display: `/latest` (the pass as JSON: satellite, time, elevation, quality, the picture's and the
  page's addresses) and `/latest/image` (the picture itself; `?size=thumb` for the small one).
  It is the best-quality pass of the last 7 days with quality 50 % or more, else the newest.
- **Advice on the minimum elevation** in Admin > Reception: when the lowest passes the station
  records (at least 6 of them in 60 days) never gave pictures, it says how high to set the
  minimum, so the RTL-SDR stays free for Raspberry-Downlink or Raspberry-AeroLink then.

## Raspberry-SatWX v1.10.0 (2026-12-24)

### Added
- **Statistics** (`/stats`, in the menu): over 30, 90 or 365 days, how many Meteor passes gave
  pictures, the best quality, the lowest pass that still gave pictures and the longest run of days
  with pictures; each satellite's success rate and average quality; quality against the height of
  the pass (each dot a pass, linked to it); half a year of days coloured by the day's best pass;
  the hours of the day; interference by week; the most-liked pictures.
- **The quality to expect** from every pass still to come, on the Passes list, Home and the
  Satellites pass box: the average of the station's own Meteor passes at that height over the
  last 60 days (shown once 4 such passes are known; hover it for how many gave pictures). Passes
  the station never tried and night passes without night channels don't count.
- **Link previews:** a capture's link shared in Discord, WhatsApp, Telegram or on social media
  shows the pass's picture, satellite, time, elevation and quality; other pages show the station's
  name and icon.

## Raspberry-SatWX v1.9.0 (2026-12-24)

### Added
- **One command updates every project:** `station-update` finds Raspberry-Downlink, Raspberry-SatWX
  and Raspberry-AeroLink on the computer and installs those with something new. `--check` only
  looks. Each install puts the command in `/usr/local/bin`; it never reboots.

### Fixed
- **An update also waits for Raspberry-Downlink's recordings**, not only for a Meteor pass.
- **The hand-over before a Meteor pass also ends Raspberry-AeroLink's second decoder** (acarsdec),
  should it ever hold the RTL-SDR.

## Raspberry-SatWX v1.8.2 (2026-12-23)

### Changed
- **The texts name your machine.** "This Pi" is only said on a Raspberry Pi; elsewhere it is the
  hardware's name, such as "this BRIX", or "this PC", in all languages. The install's summary shows
  the model.

## Raspberry-SatWX v1.8.1 (2026-12-23)

### Security
- **The admin password can't be guessed offline any more.** The forms on public pages carried a
  token made from the admin login, so anyone could try passwords against it without the bans
  noticing. Tokens and sign-in cookies are now signed with a random secret made on your station.
  **Everyone has to sign in once more after the update. Change the admin password if it was short
  or used elsewhere** (`./install_and_upgrade.sh`, answer n to "Keep these settings?").
- **Without an admin password nobody can sign in.** An empty one used to be accepted.

## Raspberry-SatWX v1.8.0 (2026-12-23)

### Added
- **Raspberry-AeroLink on the same Pi:** the new sibling project listens to aircraft data messages on
  the Meteor dongle between passes. It lets go of it by itself two minutes before a pass; as a
  second safeguard, a Meteor pass now ends its decoder when it is still there. Band scans,
  self-tests and gain sweeps ask it for the dongle (docs/two_projects.md).

### Fixed
- When the settings name an RTL-SDR that isn't connected and a pass uses the only other one, the
  sibling projects are now told about that one.
- The uninstall keeps nginx, PHP and the RTL-SDR driver when Raspberry-AeroLink is on the Pi.

## Raspberry-SatWX v1.7.1 (2026-12-22)

### Fixed
- **The Lindenblad in 3D.** About › Antennas showed only the four tilted wires in the 3D view, as
  the classic Lindenblad the gain pattern is worked out from. It now shows the parasitic version as
  you build it: the fed vertical dipole in the middle, the coax at its centre gap (centre to the
  top half, braid to the bottom half, in the Feed view) and the four wires in a lighter metal,
  labelled as not connected.

## Raspberry-SatWX v1.7.0 (2026-12-22)

### Added
- **Likes on pictures:** every picture of a capture, on its page and in the full-screen viewer, has
  a heart. Visitors can like each one once per browser and take it back with a second click. The
  totals show on the Captures and Best-of cards. A browser is told apart by a random cookie (only a
  hash of it is kept, no address); one address can add at most 120 likes an hour. Setting
  `image_likes` (on); deleting a capture deletes its likes.

## Raspberry-SatWX v1.6.0 (2026-12-22)

### Added
- **Why a pass went wrong:** each capture page starts with one line saying what most likely
  happened, from what the station measured: no data from the receiver, a night pass, interference
  inside the signal, overload at a high gain, a low pass, no signal on a high pass (antenna or
  cable), a weak signal, gaps, or a good pass.
- **Interference finder:** the spectrum of every Meteor pass is searched for narrow lines that stay
  on one frequency (the dongle, the Pi, a USB hub, a second dongle on the antenna). The capture page
  lists them (red when inside the signal), the log warns, and **Admin > Reception > Interference**
  sums them up over the last 30 days.
- **Receiver check before each pass:** when the RTL-SDR named in the settings isn't plugged in but
  exactly one other is (not Raspberry-Downlink's), the pass uses it and the log warns; with none the
  pass is skipped as "No receiver". The Home tab and the Discord alerts say so too.
- **Schedule watchdog:** when no Meteor pass is scheduled for the next 18 hours, or the orbits are
  old, the alerts check reschedules by itself (at most every 6 hours) and Home shows it.
- **Map files:** every pass with a capitals map also comes as a GeoTIFF (latitude/longitude,
  WGS 84) for QGIS and a KMZ for Google Earth, linked on its page (setting `geo_exports`).
- **Best of** (`/best`): the three best Meteor passes of each of the last 12 weeks, by quality.
- **Feed** (`/feed`): the newest captures as an Atom feed with their pictures, found by feed
  readers from any page.
- **Weekly Discord summary** on Monday mornings: passes, how many made pictures, the average
  quality and the week's best picture (setting `discord_weekly`; `scripts/weekly_summary.sh --print`
  shows it).
- **Automatic tests** (`scripts/dev/unit_tests.py`, run with the syntax checks): every call of
  `rtlsdr_list.py` has a number of arguments it accepts, every setting is on Admin > Settings, the
  changelog is read, and the new interference finder and diagnosis work.

### Changed
- The README screenshots come from a real METEOR-M2 3 pass over the Mediterranean (21/12/2026).

## Raspberry-SatWX v1.5.0 (2026-12-18)

### Added
- **The antenna in 3D** (About > Antennas): the calculated antenna as a model you can turn, zoom
  and view from the top, front or side, with its sizes labelled and its radiation pattern drawn
  around it as a coloured balloon. Drag to turn, pinch or Ctrl+wheel to zoom, full screen, and
  a slow turn. The flat drawing is one tab away.
- **The feed point up close:** a Feed view at true size shows where the coax's centre conductor
  and braid go, the gap between the halves and, on crossed antennas, the phasing line to the
  second element.
- **Matching to 50 Ω** under Connecting the coax: the feed point's impedance, what the coax sees
  directly or through a quarter-wave matching section (with the section's impedance, coax and
  length), the SWR and the signal lost to the mismatch.
- **Coax type picker** under every velocity factor setting: solid PE, foam PE, PTFE or air-spaced,
  with typical cable names.
- **Also to buy:** the hardware beside the cut list (mast, hub, insulators, connectors, ferrites,
  bolts, junction box, sealing), also on the printed sheet.
- **Wide view** (screens 992 px and wider): the model or drawing across the whole page, the
  settings below.

### Fixed
- The texts of the turnstile, eggbeater, Lindenblad, Yagi and crossed-V antennas, their coax steps
  and their pattern hints were missing from the language files and showed in English; they are
  back, in all nine languages.

## Raspberry-SatWX v1.4.0 (2026-12-18)

### Look
- **Home** opens with a recent good Meteor pass across the top, full size: the newest daylight pass
  of the last two days with quality 60 % or more, else the newest with it, else the best of three
  days. Its satellite, time, elevation and quality are written over it; tapping it opens the pass.
  Phones get the card thumbnail instead of the full-size picture.
- **Passes** has a **Timeline** view beside the list: one 24-hour strip per day with night and
  twilight shaded, each pass a bar at its time as tall as its highest elevation, coloured by
  satellite, striped red when it gave no pictures, with a line at the current time. The choice is
  remembered.
- **A capture's page** has "Compare two pictures": two of the pass's pictures on top of each
  other, with a handle to drag across (and a swap button). The pictures load only when it is opened.
- **Capture cards** have a strip along the bottom of the picture: its length is the pass's quality,
  green, amber or red.
- **One accent colour** for links, buttons, active tabs and focus rings across the site, in light
  and dark mode; cards have a soft shadow in light mode and page titles are a little larger.

## Raspberry-SatWX v1.3.2 (2026-12-18)

- **Fixed:** About > Changes listed no releases: it still looked for the old project's headings.
- **Docs:** [hardware](docs/hardware.md#one-antenna-two-dongles) explains why two dongles on one
  antenna through a plain SMA Y cable hear each other (steady lines in the Meteor band) and what to
  use instead; [band scan](docs/band_scan.md#reading-a-meteor-band-scan) has a guide to the usual
  lines in a Meteor-band scan and a one-change-at-a-time way to find their source.

## Raspberry-SatWX v1.3.1 (2026-12-17)

- **Fixed:** Admin > Reception's self-test and gain sweep, and Admin > Band scan, said "No RTL-SDR
  found to test" with a dongle connected. v1.3.0 shortened the dongle tool's arguments and the band
  scan's list of dongles (which the self-test uses too) still sent the old ones.

## Raspberry-SatWX v1.3.0 (2026-12-17)

### Settings page
- **Meteor satellites** and **Geostationary dish** are tabs of their own (one "Weather satellites"
  tab held 29 settings). Each Meteor setting is one row with METEOR-M2 3 and METEOR-M2 4 side by
  side.
- Drop-downs show names (English, RTL-SDR, Bottom right, GIS (Lambert conic), ...) instead of codes;
  the dish's satellite is a list of the ones it can receive, with Off.
- Settings that only matter when another one is on are greyed out with "not in use" until it is:
  the dish's settings without a satellite, the rtl_tcp address without that receiver, the
  Let's Encrypt and Cloudflare details, Discord's options without a webhook, the backup and reboot
  details, the time-lapse and capitals map options. They still save, and the search finds them.
- Clearer labels and help texts throughout.

### Clean-up
- The last amateur leftovers are gone from the code, the docs and the test data: the dongle role
  that named the ISS is now `downlink` (Raspberry-Downlink's dongle on the same Pi, shown as
  "Raspberry-Downlink"), the SSTV/APRS tags in Admin > Captures, the amateur file types in the disk
  pruning and the file sorting, and the ISS orbit in the test data.
- `scripts/switch.sh` names the Meteor dongle by serial and says plainly when that serial is not
  connected (a pass then fails with SatDump's "Could not find a handler for source type").
- Removed settings nobody read from the shell settings (`ANNOTATION_STYLE` and the other label
  colours, `GROUND_STATION_LOCATION`, `NTP_SERVER`) and the web panel (`DATE_FORMAT`, `GEO_MODE`).
- Removed the nine language files with only a few upstream strings (bg, hu, kr, lt, nl, pt, ro,
  ru, sr): the menu never offered them and their pages were nearly all English. A station set to one
  of them gets English.
- An `amateur=` or `iss=` entry in "Gain per receiver" (`sdr_gains`) no longer means anything and can
  be deleted.

## Raspberry-SatWX v1.2.0 (2026-12-12)

- **Admin > Settings lists the RTL-SDRs by serial number.** "METEOR-M2 3 SDR", "METEOR-M2 4 SDR"
  and "LRIT dongle" are drop-downs of the RTL-SDRs on the Pi (on USB now, or in the last
  schedule's list), each shown as serial · model · role; the dish's has Automatic too. Picking a
  Meteor dongle by serial turns "Use device strings" on. Leaving a drop-down alone saves nothing.

## Raspberry-SatWX v1.1.0 (2026-12-12)

A clean-up after the split: what Raspberry-SatWX still carried of the amateur satellites is gone,
so every page, setting and tool is about the weather satellites.

### Web panel
- **No Weather / Amateur bar** any more: Passes, Captures, Daily map, Satellites and About show the
  Meteors and the dish only. Admin > Passes has the Meteor switch only; Admin > Captures lists every
  capture without the category chips.
- **Home**: one "today" counter for the Meteor passes, the newest Meteor picture and full disk side
  by side, the weather daily map; no amateur event notes. The phone app is called SatWX, and its
  notifications are for passes and new pictures.
- **Satellites map**: the Meteors and the dish only (no ISS, APRS or amateur satellites); the pass
  details show the Meteor downlink, its dongle and gain.
- **Reception**: gains and the gain sweep for the Meteor and dish dongles.
- **Band scan**: a new **L-band** preset (1689–1699 MHz) with the geostationary downlinks marked,
  for aiming the dish, in place of the 2 m and 70 cm bands.
- About: no ISS tab; the antenna calculator opens on Meteor's 137.9 MHz.
- Fixes: the Satellites map stopped with "drawAprs is not defined" / "esc is not defined" after the
  split; the app icon had Raspberry-Downlink's ISS colours.

### Under the hood
- Removed the amateur code paths from the scripts (pass plan, overlap selection, spectrogram,
  deleting and pruning captures, the shared amateur audio folder) and the web panel (ISS and APRS
  live endpoints, unused models, about 140 language keys and 120 CSS rules).
- The Pi's sharing with Raspberry-Downlink is unchanged: its dongle is still shown (as Amateur) and
  left alone.

## Raspberry-SatWX v1.0.0 (2026-12-11)

The first release of Raspberry-SatWX: the weather-satellite part of Raspberry-Downlink v2.24.0, as a
project of its own. Raspberry-Downlink keeps the amateur satellites (the ISS, SSTV, APRS, voice and
the other amateur satellites).

### What it receives
- **METEOR-M2 3 and M2 4** (LRPT, 137.9 MHz) with SatDump 1.2.3: every picture SatDump makes, daily
  maps of each day's passes, time-lapses, channel and rain images, the capitals map, the live decode
  panel with its picture and map.
- **One geostationary weather satellite** (LRIT / HRIT, 1.7 GHz) on a dish: Elektro-L, GK-2A, GOES and
  FY-4, received all day by its own service.

### Two projects, one Pi or two
- Raspberry-SatWX and Raspberry-Downlink each run on their own, or side by side on one Pi
  ([two projects](docs/two_projects.md)). Each has its own folder (`~/raspberry-satwx`), settings
  (`~/.raspberry-satwx.conf`), pictures (`/srv/satwx`), log, web panel (its own nginx site and port:
  8080 when Raspberry-Downlink has 80) and scheduled jobs; they share the RTL-SDRs through
  `~/.ground-station`: each names the dongles it records with, Raspberry-Downlink lends its 2 m
  recordings to the Meteor dongle only around the Meteor passes, and a Meteor pass stops such a
  recording (Meteor passes come first, as before).
- **From Raspberry-Downlink v2.x:** installing Raspberry-SatWX on such a Pi brings the station's
  weather settings, Meteor and geostationary captures (pictures, recordings, daily maps,
  time-lapses) over once, and switches Meteor and the dish off in Raspberry-Downlink.

### Everything else, as in Raspberry-Downlink v2.24.0
- Home, Passes, Captures, Daily map, Satellites and About pages in nine languages, dark mode, phone
  app; Admin pages for passes, captures, settings (in tabs), band scan, reception and gain sweep,
  analytics, security, live log; backups, alerts, Discord posts, HTTPS, Cloudflare Tunnel.
