# Changelog

All notable changes to Raspberry-SatWX. Releases are `## Raspberry-SatWX vX (date)`.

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
