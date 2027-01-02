<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/raspberry-satwx-dark.svg">
    <img src="assets/raspberry-satwx-light.svg" alt="Raspberry-SatWX" width="560">
  </picture>
</p>

<h1 align="center">Raspberry-SatWX</h1>

<p align="center">
  <b>Turn a Raspberry Pi and an SDR into a weather-satellite ground station.</b><br>
  METEOR-M2 3 and M2 4 pictures (LRPT, 137.9 MHz), and on a dish a geostationary weather satellite (LRIT / HRIT).<br>
  Free and open source. Raspberry Pi OS Bookworm or Trixie, 64-bit.
</p>

<p align="center">
  ⭐ Do you like Raspberry-SatWX? <a href="https://github.com/holifo/raspberry-satwx"><b>Give it a star</b></a>: it costs nothing and helps other people find it.
</p>

<p align="center">
  <a href="https://github.com/holifo/raspberry-satwx/releases/latest"><img src="https://img.shields.io/github/v/release/holifo/raspberry-satwx?label=release&color=2f80ed" alt="Latest release"></a>
  <a href="https://github.com/holifo/raspberry-satwx/actions/workflows/checks.yml"><img src="https://img.shields.io/github/actions/workflow/status/holifo/raspberry-satwx/checks.yml?branch=main&label=checks" alt="Checks"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/holifo/raspberry-satwx?color=5fd38a" alt="Licence GPL-3.0"></a>
  <img src="https://img.shields.io/badge/Raspberry%20Pi%20OS-Bookworm%20%7C%20Trixie-c51a4a?logo=raspberrypi&logoColor=white" alt="Raspberry Pi OS Bookworm or Trixie">
  <img src="https://img.shields.io/badge/decoder-SatDump%201.2.3-f2b33d" alt="SatDump 1.2.3">
  <img src="https://img.shields.io/badge/web%20panel-9%20languages-7c5cd6" alt="9 languages">
  <a href="https://github.com/holifo/raspberry-satwx/stargazers"><img src="https://img.shields.io/github/stars/holifo/raspberry-satwx?style=flat&color=f472b6" alt="Stars"></a>
  <img src="https://img.shields.io/github/last-commit/holifo/raspberry-satwx?color=4fd1c5" alt="Last commit">
</p>

<p align="center">
  <a href="#install"><b>Install</b></a>&nbsp;·&nbsp;
  <a href="docs/USER_GUIDE.md"><b>User guide</b></a>&nbsp;·&nbsp;
  <a href="docs/webpanel_screenshots.md"><b>Screenshots</b></a>&nbsp;·&nbsp;
  <a href="docs/hardware.md"><b>Hardware</b></a>&nbsp;·&nbsp;
  <a href="docs/troubleshooting.md"><b>Troubleshooting</b></a>&nbsp;·&nbsp;
  <a href="docs/two_projects.md"><b>With Downlink and AeroLink</b></a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md"><b>Changelog</b></a>&nbsp;·&nbsp;
  <a href="https://github.com/holifo/raspberry-satwx/issues"><b>Issues</b></a>
</p>

<p align="center">
  <a href="docs/webpanel_screenshots.md"><img src="docs/assets/screenshots/home.jpg" alt="The Home page of the web panel" width="720"></a><br>
  <sub>The Home page: station status, the next passes, the newest pictures and maps.</sub>
</p>

---

<div align="center">
<table>
  <tr>
    <td align="center" width="33%"><a href="docs/assets/screenshots/live-decode.jpg"><img src="docs/assets/screenshots/live-decode.jpg" width="300" alt="Live decode"></a><br><sub><b>Passes</b>: the live decode while a pass is recorded</sub></td>
    <td align="center" width="33%"><a href="docs/assets/screenshots/capture.jpg"><img src="docs/assets/screenshots/capture.jpg" width="300" alt="A capture"></a><br><sub><b>A capture</b>: every image, spectrogram and sky track</sub></td>
    <td align="center" width="33%"><a href="docs/assets/screenshots/satellites.jpg"><img src="docs/assets/screenshots/satellites.jpg" width="300" alt="Satellites"></a><br><sub><b>Satellites</b>: live ground-track map</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/assets/screenshots/daily.jpg"><img src="docs/assets/screenshots/daily.jpg" width="300" alt="Daily map"></a><br><sub><b>Daily map</b>: a day's passes on one map, and a time-lapse</sub></td>
    <td align="center" width="33%"><a href="docs/assets/screenshots/image-viewer.jpg"><img src="docs/assets/screenshots/image-viewer.jpg" width="300" alt="Image viewer"></a><br><sub><b>Image viewer</b>: zoom into any picture</sub></td>
    <td align="center" width="33%"><a href="docs/assets/screenshots/captures.jpg"><img src="docs/assets/screenshots/captures.jpg" width="300" alt="Captures"></a><br><sub><b>Captures</b>: 30-day overview and every pass by day</sub></td>
  </tr>
</table>
<sub>Screenshots use sample passes and real METEOR-M2 imagery decoded by SatDump. Click one to enlarge; <a href="docs/webpanel_screenshots.md">every view</a>.</sub>
</div>

## Contents

- [What it receives](#what-it-receives) · [What is new](#what-is-new) · [Install](#install) · [With Raspberry-Downlink](#with-raspberry-downlink) · [Quick start](#quick-start)
- [Features](#features) · [Supported receivers](#supported-receivers) · [Update](#update) · [Re-processing a pass](#re-processing-a-pass)
- [Files and paths](#files-and-paths) · [Documentation](#documentation) · [Licence](#licence) · [Credits](#credits)

## What it receives

Raspberry-SatWX is built on [raspberry-noaa-v2](https://github.com/jekhokie/raspberry-noaa-v2) and
reworked for the weather satellites, decoding with **SatDump 1.2.3**. It began as the weather half of
**[Raspberry-Downlink](https://github.com/holifo/raspberry-downlink)**, its sibling for the amateur
satellites, which can run beside it on the same Pi ([sibling projects](docs/two_projects.md)). A third project,
**[Raspberry-AeroLink](https://github.com/holifo/raspberry-aerolink)**, listens to aircraft data messages.

| Family | Satellites | What you get |
|---|:---:|---|
| **Polar, LRPT** (137.9 MHz) | METEOR-M2 3, METEOR-M2 4 | Every composite the satellite's channels allow (MSA, Natural Colour, AVHRR 221, MCIR, IR, cold cloud tops, snow and ice, cloud phase, NDVI), a GIS-style capitals map, a daily map per day and night, a time-lapse |
| **Polar, HRPT** (1.7 GHz, *not yet tried on a real dish*) | MetOp-B, MetOp-C, METEOR-M2 4 | Full resolution and every channel, with a dish on a rotator ([how](docs/hrpt.md)) |
| **Geostationary, LRIT / HRIT** (1.7 GHz) | ELEKTRO-L3/L4/L5, GK-2A, GOES-18/19, FY-4A/B | Full-disk pictures all day from a small dish: every channel and SatDump's colour composites |

NOAA's APT satellites are gone (the last, NOAA-15, was switched off in August 2025).

Every pass, also one that gave nothing, keeps a spectrogram (waterfall, SNR, decoder lock and
elevation), a sky track and an elevation/azimuth graph.

> [!WARNING]
> **Use at your own risk.** This code has not had a security review. It is a hobby project, much of it
> written with the help of AI and tested on one working station. Don't expose the web panel to the
> internet without HTTPS ([how](docs/tls_webserver.md)) and a strong admin password, and keep the Pi's
> other services in mind.

## What is new

<details open>
<summary><b>1.22: the recording button opens the pass</b></summary>

- Home names the satellite being recorded, and the button opens its live view.
- With Raspberry-Downlink on the same computer, its running passes are shown and linked too.

</details>

<details>
<summary><b>1.21: the station at a glance in Admin</b></summary>

- Admin opens with a green, orange or red line, the receiver, the last signal, the disk space and the next pass, and what needs attention.
- A small "Admin" link in the page footer opens it.

</details>

<details>
<summary><b>1.20: clearer pictures</b></summary>

- Thick cloud shows its shape instead of plain white, and dark land is easier to see, in the MSA picture.
- Parts of a pass that were not received stay dark. They used to look like thick cloud or clear sky.
- Colour pictures are lightly sharpened. One setting turns it all off ([how](docs/picture_enhancements.md)).

</details>

<details>
<summary><b>1.19: HRPT with a tracking dish</b></summary>

- MetOp-B, MetOp-C and METEOR-M2 4 in full resolution on 1.7 GHz, with a dish on the antenna rotator and its own
  receiver ([how](docs/hrpt.md)). Tested with simulated signals, not yet on a real dish: reports are welcome.
- The rotator has an elevation correction, a Sun button to check the aim, and shows how far off the satellite it points.

</details>

<details>
<summary><b>1.18: five colour themes</b></summary>

- Solarized Light, Nord, Dracula, Gruvbox and Neon (true black for OLED screens, with neon lines), beside Light and Dark.
- Every page measured in every theme, from phone to computer: easier small text, no more cut-off parts.
- Texts that had fallen back to English are translated again in all nine languages.

</details>

<details>
<summary><b>1.17: weak passes get a second try</b></summary>

- The station can keep the raw recordings of the last passes and decode a weak one again with its
  interference taken out ([how](docs/raw_recordings.md)).
- An alert when the Meteors' signal falls below the station's own average.
- The web panel brings its own styles, icons and map scripts: no other site is needed to show it.

</details>

<details>
<summary><b>1.16: the satellite's own faults</b></summary>

- A pass on which the satellite sent a bare carrier without data says so, and no longer counts against the
  station in Statistics, the expected quality and the alerts.
- A proper page for an address or a pass that isn't there, and the right lock time on the spectrogram.

</details>

<details>
<summary><b>1.15: the dish through rtl_tcp</b></summary>

- The install works where sudo asks for a password, as on a Debian PC (1.15.1).
- The geostationary dish can use an RTL-SDR on another computer, through an `rtl_tcp` server of its own
  ([how](docs/geostationary.md#an-rtl-sdr-at-the-dish-rtl_tcp)).
- When that server or the network stops, the station says so and connects again by itself.

</details>

<details>
<summary><b>1.14: the rotator follows both passes</b></summary>

- Two passes in a row that share less than a minute both get the antenna rotator: it follows the first
  to its end, then turns to the second. Longer overlaps still go to the higher pass.

</details>

<details>
<summary><b>1.13: choose who turns the antenna</b></summary>

- Pick which satellites use the antenna rotator; the others record without turning it.
- After a boot, scheduling waits until the computer's time is right.

</details>

<details>
<summary><b>1.12: an antenna rotator</b></summary>

- With a rotator (any one Hamlib drives) the antenna turns to every pass, follows the satellite and parks.
- One rotator can be shared with Raspberry-Downlink, on one computer or two: the higher pass gets it.
- Admin > Rotator moves it by hand; the Passes page shows where it points during a pass.
- The Daily page lists the passes left off its maps, with the reason (1.12.1).

</details>

<details>
<summary><b>1.11: take the pictures with you</b></summary>

- One zip of every picture of a pass, and a Share button on its page.
- `/latest` and `/latest/image`: the newest good picture at a fixed address, for another website or
  a smart display.
- Admin > Reception says when the lowest passes never give pictures, and how high to set the minimum.

</details>

<details>
<summary><b>1.10: the station in numbers</b></summary>

- A Statistics page: success rate and quality per satellite, quality against the height of the
  pass, half a year of days at a glance, the best hours, interference by week, the most-liked pictures.
- Every pass still to come shows the quality to expect, learned from the station's own passes at
  that height.
- A capture's link shared in a chat app or on social media shows the pass's picture.

</details>

<details>
<summary><b>1.9: one command to update</b></summary>

- `station-update` updates every Raspberry project on the computer, and waits for a pass being recorded.

</details>

<details>
<summary><b>1.8: beside Raspberry-AeroLink</b></summary>

- [Raspberry-AeroLink](https://github.com/holifo/raspberry-aerolink) can use the Meteor RTL-SDR between
  passes and hands it back before each one.
- Admin sign-ins are signed with a random secret made on your station, and nobody can sign in while
  no admin password is set.
- The pages call your computer by its name (a Raspberry Pi, a BRIX, a NUC, else a PC).

</details>

<details>
<summary><b>1.7: likes</b></summary>

- Visitors can like each picture of a capture, once per browser, on its page and in the viewer;
  the totals show on the Captures and Best-of cards.

</details>

<details>
<summary><b>1.6: the station explains itself</b></summary>

- Each capture page starts with one line saying what went right or wrong (antenna, interference,
  overload, a low pass, the receiver, night), and lists the steady interference lines heard in the
  pass; Admin > Reception sums them up over 30 days.
- Before each pass the station checks that the RTL-SDR in the settings is plugged in, uses the only
  other one if it isn't, and warns on Home and Discord. With no passes scheduled it reschedules by itself.
- Every pass as map files: a GeoTIFF for QGIS and a KMZ for Google Earth.
- A Best-of page (the best passes of each week), an Atom feed of new captures and a weekly Discord summary.

</details>

<details>
<summary><b>1.5: the antenna in 3D</b></summary>

- About > Antennas shows the calculated antenna as a 3D model with its radiation pattern around it,
  and a true-size view of the feed point: where the centre conductor, the braid and the phasing
  line go.
- Matching to 50 Ω with the SWR, a coax type picker, the hardware to buy beside the cut list, and a
  wide view.

</details>

<details>
<summary><b>1.4: a fresher look</b></summary>

- Home opens with a recent good pass, full width.
- Passes has a 24-hour timeline beside the list, with day and night shaded.
- A capture's page can compare two of its pictures with a slider.
- Capture cards show the pass's quality as a coloured strip, and the site has one accent colour.

</details>

<details>
<summary><b>1.3: a tidier settings page</b></summary>

- Meteor and dish settings have tabs of their own, with METEOR-M2 3 and M2 4 side by side.
- Drop-downs show names, and settings that don't apply yet are greyed out.
- The last leftovers of the amateur satellites are gone.

</details>

<details>
<summary><b>1.2: dongles by serial number</b></summary>

- Admin > Settings picks the Meteor dongle and the dish's dongle from a list of the Pi's RTL-SDRs
  by serial number.

</details>

<details>
<summary><b>1.1: weather satellites only</b></summary>

- Everything left over from Raspberry-Downlink after the split is gone; every page and setting is
  about the Meteors and the dish.
- Band scan has an **L-band** preset for aiming the dish at the geostationary downlinks.
- The Satellites map works again (it stopped on a call to removed code).

</details>

<details>
<summary><b>1.0: Raspberry-SatWX on its own</b></summary>

- The weather part of Raspberry-Downlink v2.24.0 as a project of its own: Meteor LRPT and the
  geostationary dish, with every page, map and tool it had.
- Runs alone, or beside Raspberry-Downlink on the same Pi, sharing the RTL-SDRs
  ([two projects](docs/two_projects.md)).
- A Pi that ran Raspberry-Downlink v2.x keeps its Meteor and dish captures: they move over on the
  first install.

</details>

## Install

| What | You need | How |
|---|---|---|
| **Computer** | Raspberry Pi 4 or 5, or a 64-bit Debian PC | Raspberry Pi OS **Bookworm** or **Trixie**, 64-bit. Both have a ready SatDump package ([Trixie](docs/trixie.md)) |
| **Receiver** | An RTL-SDR, Airspy, HackRF, SDRplay or MiriSDR, or an RTL-SDR on another computer through `rtl_tcp` | The install sets up its drivers ([receivers](docs/receivers.md)) |
| **Antenna** | A 137 MHz antenna such as a QFH or V-dipole | The About > Antennas tab calculates one and prints a build sheet. To share it with another dongle, use an LNA and a proper splitter, not a Y cable ([hardware](docs/hardware.md#one-antenna-two-dongles)) |
| **Geostationary** *(optional)* | A 60 cm-1 m dish with a 1.7 GHz LNA and a receiver of its own | ([geostationary](docs/geostationary.md)) |
| **HRPT** *(optional)* | An 80 cm-1.2 m dish on a rotator, a 1.7 GHz feed and LNA, and a receiver of its own | ([HRPT](docs/hrpt.md)) |

```bash
sudo apt install git -y
cd ~ && git clone https://github.com/holifo/raspberry-satwx raspberry-satwx
cd raspberry-satwx
./install_and_upgrade.sh
```

> [!IMPORTANT]
> The folder must be `~/raspberry-satwx`.

A first install asks about your station: name, location (latitude, longitude, altitude), the text
on the images, receiver (from a list), SD card or SSD, gains, bias tee, web panel port, admin login
and an optional Discord webhook. Enter keeps the value shown. The answers are saved in
`config/settings.local.yml` (not in git), which overrides `config/settings.yml`. The install then
checks the system, runs Ansible, sets up the web panel, schedules the passes and prints the web
panel's address.

> [!NOTE]
> **On a Pi that does other jobs too:** the web panel has an nginx site of its own (`satwx`); Debian's
> sample site is switched off when it would take the same port. A Pi that already keeps its clock
> with chrony or openntpd keeps it. Everything the install removes, replaces or adds is listed in
> [what the install changes](docs/install_changes.md).

<details>
<summary><b>Coming from raspberry-noaa-v2</b></summary>

A raspberry-noaa-v2 station keeps its settings and Meteor captures:

```bash
cd ~ && git clone https://github.com/holifo/raspberry-satwx raspberry-satwx
~/raspberry-satwx/scripts/tools/upgrade_from_noaa_v2.sh
```

It needs Bookworm or Trixie, 64-bit; an older system saves the station to a file first
(`--export`) and loads it on the new one (`--import`). See
[upgrading from raspberry-noaa-v2](docs/upgrade_from_noaa_v2.md).

</details>

## With Raspberry-Downlink

[Raspberry-Downlink](https://github.com/holifo/raspberry-downlink) is the sibling project for the
amateur satellites. Install both on one Pi, or each on its own:

```bash
cd ~ && git clone https://github.com/holifo/raspberry-downlink raspberry-downlink
cd raspberry-downlink && ./install_and_upgrade.sh
```

Each keeps its own folder, settings, pictures, web panel (Raspberry-SatWX on port 8080 when the other
has 80) and passes; they share the RTL-SDRs and never record on the same one at once. A Pi that ran
Raspberry-Downlink v2.x gets Raspberry-SatWX when Raspberry-Downlink is updated to v1.0.0 (the
split), with its Meteor and dish captures moved over. See [two projects](docs/two_projects.md).

### Aircraft messages: Raspberry-AeroLink

[Raspberry-AeroLink](https://github.com/holifo/raspberry-aerolink) shows the data messages airliners send
near 137 MHz (VDL Mode 2), and classic ACARS with a second RTL-SDR: the flights heard, their messages in
plain words, a map and statistics. It uses the Meteor RTL-SDR and antenna of this station between the passes, or its own:

```bash
cd ~ && git clone https://github.com/holifo/raspberry-aerolink && cd raspberry-aerolink && ./install_and_upgrade.sh
```

## Quick start

1. Install as above and open the address the install prints.
2. **Home** shows the next pass with a countdown; **Passes** lists the coming days.
3. When a pass starts, **Passes** shows the live decode: spectrum, waterfall, SNR, locks and the picture so far.
4. A few minutes after it ends, its pictures are on **Captures**, and the day's map on **Daily map**.
5. Settings and the Meteor switch are in the Admin panel at `/admin/passes`.

> [!TIP]
> No pictures? **Admin > Reception** and the pass's spectrogram tell you whether the signal reached
> the station, and [troubleshooting](docs/troubleshooting.md) goes through the usual causes.

## Features

**Recording and decoding**
- Schedules every METEOR-M2 3 / M2 4 pass above 15° with `at`, from CelesTrak orbits (backups: the TLE API, AMSAT, the SatNOGS DB).
- Records and decodes each pass live with SatDump and makes every image the satellite's channels allow, annotated with the station's details.
- Points an [antenna rotator](docs/rotator.md) at every pass, if you have one; it can be shared with Raspberry-Downlink.
- Receives [HRPT](docs/hrpt.md), the full-resolution pictures of the MetOps and METEOR-M2 4, with a dish on that rotator (not yet tried on real hardware).
- Drops the images of channels that carry no picture, and keeps the decoded frames (`.cadu`) of the last passes for re-processing.

**The web panel** (nine languages: English, Deutsch, Français, Italiano, Español, Ελληνικά, 中文, हिन्दी, العربية; light or dark)
- **Home:** a recent good pass across the top, status, the next passes, the best pass of the day, the newest pictures and maps, sun and moon, notes and, if you switch it on, the space weather (Kp index).
- **Passes:** passes by day, as a list or a 24-hour timeline, with frequency, receiver, gain and the quality to expect, and a live decode panel while a pass is recorded.
- **Captures:** a 30-day overview and every pass by day, with a zoomable image viewer, a slider to compare two pictures, likes, sharing and one zip per pass; the dish's full disks sit with the Meteor passes.
- **Daily map:** every pass of a day on one map (day and night) and a time-lapse, in a GIS look; a pass left off the maps is listed with the reason.
- **Statistics** and **Best of:** success rate and quality per satellite, by height, day and hour, and the best passes of each week.
- **Satellites:** a live ground-track map of every satellite the station records, its details and the coming passes.
- **About:** the station and its version, the Meteor-M satellites, an **Antennas** tab with calculators for ten antennas (3D model, live drawing, cut list, printable build sheet, coax connection, gain pattern, feed line and front end), the changes and the sources.
- **Phone app:** install the panel on a phone's home screen, with notifications before a pass and for new pictures (HTTPS).

**The Admin panel** (`/admin/passes`, behind a sign-in)
- **Passes** and **Captures** to delete, the Meteor switch, and **Settings**: every station setting, in tabs by section ([how](docs/admin_settings.md)).
- **Band scan:** a waterfall and spectrum of four bands or a range you set, with a guide to the lines it shows ([how](docs/band_scan.md)).
- **Reception:** PPM, best gain, a horizon map, a self-test of each RTL-SDR and a gain sweep that
  suggests each receiver's gain ([gain](docs/gain.md)).
- **Rotator:** where the antenna points, and moving it by hand (with a rotator set up).
- **Analytics:** page views per day and hour, pages, countries on a world map, counted on the Pi.
- **Security:** wrong sign-ins and banned addresses. **Live log:** CPU, temperature, memory, SDR, disk and the station log, live.

**Looking after itself**
- Optional Discord posts for each pass and alerts when the station needs a look ([how](docs/discord.md)).
- A nightly backup to a USB stick or share with a one-command restore ([how](docs/backups.md)).
- The oldest captures deleted when the disk fills up ([pruning](docs/pruning.md)), a daily update check, an optional maintenance reboot.
- Free HTTPS with a Let's Encrypt certificate through DuckDNS ([how](docs/tls_webserver.md)).
- A Cloudflare Tunnel to reach the panel without showing the station's IP address ([how](docs/cloudflare_tunnel.md)).

<details>
<summary><b>The geostationary dish</b></summary>

- `geo_sat` (empty = off) receives one of ELEKTRO-L3/L4/L5, GK-2A, GOES-18/19 or FY-4A/B without
  stop, on a receiver of its own; `scripts/geo.sh` sets it up and shows where to point the dish.
  One set of pictures is kept every `geo_interval` minutes. See [geostationary](docs/geostationary.md).

</details>

## Supported receivers

| Receiver | Meteor LRPT | Geostationary dish | Notes |
|---|:---:|:---:|---|
| RTL-SDR (Blog V3/V4 and others) | ✅ | ✅ (LRIT) | The install builds the RTL-SDR Blog drivers; two dongles are told apart by serial |
| RTL-SDR through `rtl_tcp` | ✅ | ✅ | The dongle on another computer on the network; the dish needs a server of its own |
| Airspy Mini, R2, HF+ Discovery | ✅ | ✅ (Mini, R2) | |
| HackRF One | ✅ | ✅ | |
| SDRplay RSP | ✅ | ✅ | The install fetches SDRplay's API (you accept its licence) |
| MSi2500 (MiriSDR) | ✅ | ✅ | |

✅ works · ❌ not possible. More in [receivers](docs/receivers.md) and [hardware](docs/hardware.md).

## Update

One command updates every Raspberry project on the computer (Raspberry-Downlink, Raspberry-SatWX,
Raspberry-AeroLink):

```bash
station-update
```

It installs only what is new, waits for a pass that is being recorded and never reboots;
`station-update --check` only says what is new. Every install since v1.9.0 adds the command; an older station updates once with

```bash
cd ~/raspberry-satwx && git pull && ./install_and_upgrade.sh
```

An upgrade shows the station's settings and asks whether to keep them; answer `n` to go through
the questions again. Questions added in a newer version are asked once. With `-y` it keeps them
without asking. About > Station and the footer say when an update is out.

## Re-processing a pass

<details>
<summary><b>Decode a kept recording again</b></summary>

The decoded frames of the last 5 passes are kept. To decode one again offline and publish it on the
web panel (for example a pass whose live processing failed):

```bash
cd ~/raspberry-satwx && ./scripts/reprocess_meteor.sh
```

It lists the recordings and asks which to process. `-a` processes every recording that isn't on
the site yet, `all` processes every one, `-l` only lists them, and `./scripts/reprocess_meteor.sh 2`
processes number 2. `./scripts/daily_map.sh --all` redraws the daily maps that can still be redrawn.

To redo everything the station still has data for in one go (every kept recording, the daily maps,
and the time-lapses), for example after changing how the maps look:

```bash
cd ~/raspberry-satwx && ./scripts/reprocess_all.sh
```

</details>

## Files and paths

| What | Where |
|---|---|
| Code, database, settings | `~/raspberry-satwx` (`config/settings.yml`, your answers in `config/settings.local.yml`, `db/panel.db`) |
| Shell settings made by the install | `~/.raspberry-satwx.conf` |
| Log | `/var/log/raspberry-satwx/output.log` |
| Images / recordings | by category, satellite and day: `/srv/satwx/images/meteor/…`, `/srv/satwx/images/geo/…`, `/srv/satwx/audio/meteor` ([folders](docs/folders.md)) |
| Web panel | `/var/www/satwx` |

## Documentation

| Topic | Pages |
|---|---|
| **Start here** | [User guide](docs/USER_GUIDE.md) · [two projects](docs/two_projects.md) · [troubleshooting](docs/troubleshooting.md) · [screenshots](docs/webpanel_screenshots.md) · [changelog](CHANGELOG.md) |
| **Station** | [hardware](docs/hardware.md) · [antenna rotator](docs/rotator.md) · [HRPT with a dish](docs/hrpt.md) · [receivers](docs/receivers.md) · [two RTL-SDRs](docs/two_rtlsdrs.md) · [gain](docs/gain.md) · [Trixie](docs/trixie.md) · [what the install changes](docs/install_changes.md) · [where the files are](docs/folders.md) · [upgrading from raspberry-noaa-v2](docs/upgrade_from_noaa_v2.md) |
| **Satellites** | [METEOR-M2 LRPT](docs/meteor.md) · [decoding a pass again](docs/raw_recordings.md) · [picture enhancements](docs/picture_enhancements.md) · [geostationary](docs/geostationary.md) |
| **Web panel and images** | [Admin settings](docs/admin_settings.md) · [band scan](docs/band_scan.md) · [the image label](docs/annotation.md) · [posting to Discord](docs/discord.md) |
| **Upkeep** | [backups](docs/backups.md) · [pruning](docs/pruning.md) · [HTTPS](docs/tls_webserver.md) · [Cloudflare Tunnel](docs/cloudflare_tunnel.md) |

## Licence

GPL-3.0, as the project it is based on. See [LICENSE](LICENSE).

## Credits

* **holifo (SV5QNF)**: Raspberry-SatWX, the weather half of Raspberry-Downlink (Raspberry-LRPT before that), the rework of raspberry-noaa-v2 for METEOR LRPT and the geostationary satellites. Much of the code,
  documentation and translations was written with the help of AI ([Claude](https://www.anthropic.com/claude)
  by Anthropic), to holifo's instructions and tested on a working station.

<details>
<summary><b>The projects it grew from</b></summary>

* **[jekhokie](https://github.com/jekhokie/raspberry-noaa-v2)**: raspberry-noaa-v2, the project Raspberry-SatWX is built on.
* **[MihajloPi](https://github.com/MihajloPi/raspberry-noaa-v2)**: the raspberry-noaa-v2 fork it started from. Brought in SatDump
  for live Meteor decoding and support for Airspy, HackRF and SDRplay receivers.
* **[Richard AI4Y](https://www.qrz.com/db/AI4Y)**: Debian 12 (Bookworm) and 64-bit Raspberry Pi OS support, the verification
  tool, the backup/restore and uninstall utilities, and SatDump/predict packages for the Pi.
* **[Dom Robinson](https://github.com/dom-robinson)**: Meteor enhancements in raspberry-noaa-v2.
* **[Nico Rey](https://github.com/reynico/raspberry-noaa)** and **[haslettj](https://www.instructables.com/id/Raspberry-Pi-NOAA-Weather-Satellite-Receiver/)**:
  raspberry-noaa and the original Raspberry Pi weather-satellite receiver guide that started it all.
* **[Silvio I6CBI](https://www.qrz.com/db/I6CBI)**: testing of the SDRplay and MiriSDR receivers.

</details>

<details>
<summary><b>Software it uses</b></summary>

* **[SatDump](https://github.com/SatDump/SatDump)**: records and decodes the Meteor LRPT passes and makes the images and maps.
* **Backup orbit (TLE) sources** when CelesTrak can't be reached, tried in this order: the
  **[TLE API](https://tle.ivanstanojevic.me)** (in NASA's API catalogue), **[AMSAT](https://www.amsat.org/keplerian-elements-res)**'s
  daily file, and the **[SatNOGS DB](https://db.satnogs.org)** (Libre Space Foundation).
* **[predict](https://github.com/kd2bd/predict)** by John Magliacane, KD2BD: pass predictions.
* **[RTL-SDR Blog drivers](https://github.com/rtlsdrblog/rtl-sdr-blog)**: the RTL-SDR driver the install builds.
* **[d3](https://d3js.org)** and **[satellite.js](https://github.com/shashwatak/satellite-js)**: the live map on the Satellites page.
* **[flag-icons](https://github.com/lipis/flag-icons)** (MIT): the flags in the language menu.
* **[IP Geolocation by DB-IP](https://db-ip.com)** (CC BY 4.0): the free IP to Country Lite list
  that Admin > Analytics looks visitors' countries up in, on the Pi itself.
* **[John Coppens, ON6JC](https://jcoppens.com/ant/qfh/calc.en.php)**: the QFH calculator whose formulas
  the Antennas tab uses (conductor-diameter correction table, loop factors, bending correction), with
  the results checked against **[KF8EEZ](https://kf8eez.github.io/qfh-antenna/)**'s port of it.

</details>

---

<p align="center"><sub>Questions and bug reports: <a href="https://github.com/holifo/raspberry-satwx/issues">GitHub Issues</a>. 73 de holifo.</sub></p>
