# Changelog

All notable changes to Raspberry-SatWX. Releases are `## Raspberry-SatWX vX (date)`.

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
