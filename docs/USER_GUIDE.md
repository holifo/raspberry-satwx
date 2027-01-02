# Raspberry-SatWX · User guide

A guide to running the station day to day: what it does on its own, what each page of the web
panel shows, the commands you will use, the settings worth knowing, and what to do when something
goes wrong. For installing, see the [README](../README.md).

- [How the station works](#how-the-station-works)
- [The life of one pass](#the-life-of-one-pass)
- [The web panel](#the-web-panel)
- [The daily map](#the-daily-map)
- [Running beside Raspberry-Downlink](#running-beside-raspberry-downlink)
- [Antenna rotator](#antenna-rotator)
- [Backups, alerts and a full disk](#backups-alerts-and-a-full-disk)
- [Posting to Discord](#posting-to-discord)
- [Commands](#commands)
- [Settings worth knowing](#settings-worth-knowing)
- [Troubleshooting](#troubleshooting)
- [Files and paths](#files-and-paths)

---

## How the station works

Everything runs by itself. Once a day the station downloads fresh orbits and schedules the passes;
each pass is then recorded, decoded and published without anyone touching it. A geostationary
dish, if there is one, is received all day by a service of its own ([geostationary](geostationary.md)). A dish on a
rotator can record the polar satellites' HRPT beside the Meteors ([HRPT](hrpt.md)).

```mermaid
flowchart LR
    A[CelesTrak, else backups<br/>orbits, daily 00:01] --> B[schedule.sh<br/>passes above 15°]
    B -->|at jobs| C[receive_meteor.sh<br/>SatDump live]
    C --> D[Images<br/>labels, thumbnails,<br/>graphs, spectrogram]
    C --> E[Recording .cadu<br/>last 5 passes]
    C --> F[Product<br/>kept 2 days]
    D --> W[Web panel]
    F --> M[daily_map.sh<br/>day + night maps]
    M --> W
    E -.->|reprocess_meteor.sh| D
```

| Piece | What it does |
|---|---|
| **Orbits** | `schedule.sh` downloads METEOR-M2 3 and M2 4 orbits (TLEs) from CelesTrak every night; if CelesTrak can't be reached, from the backups in this order: the TLE API (tle.ivanstanojevic.me), AMSAT's daily file, the SatNOGS DB. Every TLE line must carry the right satellite number and pass its checksum; if every source fails, it keeps yesterday's. SatDump uses these and doesn't download its own. |
| **Scheduling** | Every pass above 15° for the next 7 days, day and night, as `at` jobs. Overlapping passes: the better one is kept. |
| **Recording** | SatDump 1.2.3 records and decodes live from the receiver: RTL-SDR, Airspy, HackRF, SDRplay or MiriSDR ([receivers](receivers.md)) (`satdump live meteor_m2-x_lrpt`). |
| **Images** | Every composite the satellite's channels allow, each with the station label, plus thumbnails, a sky track, an elevation/azimuth graph and a spectrogram. |
| **Daily map** | After each pass, the day's passes are joined onto one map (see [below](#the-daily-map)). |
| **Web panel** | nginx + PHP on the Pi; public at the station's address. |

## The life of one pass

```mermaid
sequenceDiagram
    participant at as at job
    participant R as receive_meteor.sh
    participant S as SatDump
    participant W as Web panel
    at->>R: start at AOS
    R->>S: satdump live (≈15 min)
    Note over S: decodes while recording,<br/>spectrogram sampled every second
    S-->>R: composites + product
    R->>R: keep product, rotate northbound,<br/>labels + thumbnails (4 at a time)
    R->>R: sky track, elevation graph
    R->>W: database row: capture appears
    R-)R: daily map redrawn in the background
    R-)R: posted to Discord, if set up
```

After the pass, SatDump builds its composites (a few minutes), then the station labels and
thumbnails the images, one per CPU core. The capture appears on the site when that is done; the
day's maps follow a little later.

**Day or night:** a pass is "day" when the sun is above the horizon at the station. Day captures
show visible-light composites first (MSA, AVHRR 221, Natural Color), night captures show infrared
first (MCIR, 10.8 µm, 3.9 µm). A satellite only sends three of its six channels, so a pass only has
the composites those channels allow.

## The web panel

| Page | Address | What it shows |
|---|---|---|
| **Home** | `/` or `/home` | The start page: a recent good pass across the top, station status (receivers, temperature, disk; amber or red when something is wrong, red while recording with a link to the live view), the next pass with a countdown and the five after it, the best pass of the next 24 hours, the newest pictures, the dish's newest full disk and today's daily maps, today's passes decoded and the Meteors' 7-day signal quality, sunrise, sunset and the moon at the station, the space weather (NOAA SWPC's Kp index, with `space_weather: true`; fetched hourly), and notes: failing passes, station alerts (a receiver missing, a full disk, a hot Pi, under-voltage, old orbits, the HTTPS certificate, a failed backup), an update, a Meteor sending daylight channels only. At the bottom, **Phone app**: install the panel on your phone's home screen and turn on notifications for passes and new pictures (needs HTTPS) |
| **Passes** | `/passes` | Station bar (name, grid square, Recording / Waiting), next pass countdown, live decode panel while recording, passes grouped by day as a list or a 24-hour timeline |
| **Captures** | `/captures` | The last 30 days first: totals and a chart with one mark per pass (signal quality; the dish's full disks above the line; tap a mark to open the pass). Then the passes by day, with filters. Every recorded pass keeps its page: the ones that gave nothing sit folded under their day with their spectrogram and the reason. "About the images" explains the channels and every image type |
| **One capture** | click a card | Pass details, every image (zoomable viewer), graphs, spectrogram, recording download |
| **Daily map** | `/daily` | One map per day of all day passes, one of all night passes, the day's time-lapse, and any pass left off the maps with the reason |
| **Satellites** | `/satellite` | Live map of both satellites, the selected one's details, the coming passes |
| **Statistics** | `/stats` | The station in numbers over 30, 90 or 365 days ([below](#statistics)) |
| **Best of** | `/best` | The best passes of each of the last 12 weeks; linked from Captures and the footer |
| **Live log** | `/log` | CPU, temperature, memory, SDR (with two or more RTL-SDRs, each one with what it records), disks, next pass, and the station log live. Only after signing in to Admin (setting `live_log_public` opens it to everyone); not in the top menu: open it from the Admin tabs |
| **About** | `/about` | The installed version and the daily update check (up to date, or "update available" with the command to run; the footer shows "vX available" too; `update_check: false` turns it off), credits, a photo of your station if you add one (`./scripts/station_photo.sh`); in tabs: Station (this), Meteor-M (satellites working now, every launch and plan, the LRPT signal, the instruments), Antennas (calculators, a 3D model with the radiation pattern and the feed point up close, matching to 50 Ω, what to buy, printable build sheets), Changes and Sources. `/about#meteor`, `#antennas` and `#sources` open a tab directly |
| **Admin** | `/admin/passes`, or the small "Admin" link in the footer | The station at a glance (a green, orange or red line, the receiver, the last signal, the disk space, the next pass, and what needs attention, checked every 10 minutes). Delete passes and captures, switch Meteor on or off, and **Settings** (`/admin/settings`): every station setting, in tabs by section ([how](admin_settings.md)), and **Band scan** (`/admin/scan`): a waterfall and spectrum of one of four bands or a range you set, for up to an hour, shown only there ([how](band_scan.md)), **Rotator** (`/admin/rotator`, once an antenna rotator is set up): where the antenna points, and moving it by hand ([how](rotator.md)), **Reception** (`/admin/reception`): the frequency correction (PPM) to set, measured on every Meteor pass, the gain that decodes best per satellite, a horizon map of where across the sky the signal is lost, advice on the minimum elevation when the lowest passes never give pictures, the gain sweep ([how](gain.md)), the steady interference lines of the last 30 days, and a ten-second self-test of each RTL-SDR, **Security** (`/admin/security`): wrong sign-ins and the addresses banned for them, with a button to lift a ban, and **Analytics** (`/admin/analytics`): views and visitors of the public pages per day and hour, the pages, the visitors' countries on a world map (looked up on the Pi with DB-IP's free list, downloaded monthly), where visitors came from, devices, browsers and languages, counted in the station's own database with no addresses kept (setting `page_analytics`); needs the admin password, asked on a sign-in page, with **Sign out** at the end of the admin tabs ([change it](admin_settings.md#never-on-the-page)). Use it over HTTPS ([HTTPS done for you](tls_webserver.md)) |

**On every page:** the language menu (flag, top right: English, Deutsch, Français, Italiano,
Español, Ελληνικά, 中文, हिन्दी, العربية), the palette button for the colours, and the UTC and local
clocks. The palette has "As the device" (light or dark, whichever your phone or computer uses), Light, Dark and five
themes: Solarized Light, Nord, Dracula, Gruvbox and Neon, which is true black for OLED screens. The browser remembers your language and theme. The top menu has an icon for each page; on
a phone, and in any window under 1080 px wide, it shows only the icons (hold or hover for the name). The footer shows the station's
version, linked to the project on GitHub, and says "vX available" when an update is out.

**Passes page**

- **List or Timeline:** the buttons above the passes switch between the list and a timeline: one
  24-hour strip per day with night and twilight shaded, each pass a bar at its time, as tall as its
  highest elevation, in its satellite's colour, striped red when it gave no pictures. The browser
  remembers your choice.
- **Each pass** shows, under its times, the frequency and mode it records (e.g. 137.900 LRPT)
  and the RTL-SDR it uses (#index and model).
- **Tap a finished pass** that was captured to open its capture page. **Tap any other pass** to open it on the Satellites tab with its track drawn and a **Pass details** box:
  when, how high, where it rises, its status (with a link to the capture once made), every
  frequency it records or also decodes from the same recording (and which decoder), the receiver
  (index, model, serial, own or shared), gain and bias tee, how it is recorded (SatDump live or the
  whole-band recording) and the largest Doppler shift to expect.
- **Live decode** (while a pass is recorded, under the next-pass card), updated every second
  from SatDump: the spectrum (±160 kHz, the LRPT band shaded, green once locked) with a scrolling
  waterfall; the SNR and its peak; the **Viterbi** and **frame sync** lights (green = the decoder
  is locked and frames are coming in); the Viterbi BER (lower is better, under about 0.17 when
  locked); Reed-Solomon corrections; the frequency offset; and a graph of the SNR through the pass,
  shaded where frames were synced. The constellation is **estimated from the SNR**: SatDump 1.2.3
  keeps its real one to itself. After LOS it says the images are being decoded, then hides.
  - **Live picture** (`live_preview`, on a Pi with 4 or more cores): about every 45 seconds the
    frames received so far are decoded at the lowest priority and shown as a small picture
    (channel 2 by day, infrared at night, north up), with its line count. The first one appears
    a minute or two into the pass, once frames are coming in. SatDump stops each of these
    decodes before its slow products step, so one takes a few seconds. The finished images
    still come after the pass.
  - **Live map**: beside the live picture, the satellite on a small live map with the
    pass being recorded drawn from AOS to LOS and fitted to the frame, its coverage circle and a
    progress panel (% done, elevation, time left). Without a live picture the map takes the whole
    row.
- **Pass list icons:**

  | Icon | Meaning |
  |---|---|
  | ✓ | Captured: tap it to open the capture |
  | red dot | Recording now |
  | ✗ | Missed: the row also says why (below) |
  | ⚠ | Clashes with another pass |
  | ⊘ | Not scheduled |
  | sun / moon | Day or night pass |
  | grey bar | Below 30° (weak) |
  | 78 % | The pass's **quality**: how much of the time the satellite was above the minimum elevation the decoder was locked (green 70 % and over, amber 40–69 %, red under 40) |

- **Why a pass gave nothing** (shown under its time):

  | Reason | What it means | What to check |
  |---|---|---|
  | No signal heard | Peak SNR under 3 dB | Antenna, cable, connectors, LNA / bias tee; a very low pass |
  | The satellite sent no data | A bare carrier without data for 2 minutes or more | Nothing: the satellite's fault. It isn't counted in Statistics or the expected quality |
  | Signal too weak to decode | A signal, but the decoder never locked | Gain, interference, a low pass |
  | Decoded too briefly for a picture | Locked only for a moment | A low pass, or obstructions |
  | Receiver problem | SatDump stopped long before the pass ended | Is the SDR plugged in? Is something else using it? The Live log |
  | not recorded | No recording at all | The Pi was off or busy, or the job didn't run |

- **Station warning:** when the last 3 Meteor passes all gave nothing, a red box at the top of the
  page lists them with their reasons. It goes away with the next good pass.

**Satellites page**

- **Map:** the buttons on the map: **+ / −** zoom around the station, the **target** shows the
  whole world, the **pin** zooms to the station's reception area, and the last one is **full
  screen**. Double-click zooms in; Ctrl + wheel zooms with a mouse; pinch on a phone.
- **While a satellite is in range** a panel next to it shows how far through the pass it is,
  its elevation and the time left.
- **Details** of the selected satellite (M2 3 / M2 4 tabs, or the pass you tapped): position,
  altitude, speed, direction and elevation from the station, distance, sunlight or shadow, the
  current or next pass, and its orbit (number, period, inclination, height, IDs, downlink, age of
  the orbit data).
- **Coming passes:** tap one to draw its track with its AOS and LOS times.

**Meteor-M page:** the satellites working now, a timeline of every launch and the planned ones,
the LRPT signal and the instruments, with the sources and the date they were checked.

**Captures:** the **Signal quality** chart at the top has one bar per pass of the last 30 days
(in the satellite's colour, hover or hold for the details) and the average as a dashed line; use it
to see whether a change of gain, antenna or cable helped. Each card and each capture's page show
the pass's quality; the capture page also shows the peak SNR and how long the decoder was locked.

**A capture's page** starts with a one-line diagnosis of the pass (good, weak, low,
interference, overload, no signal, receiver trouble, night) and, when the spectrum showed narrow
lines that stayed put, a **Steady lines heard** row ([what they mean](troubleshooting.md#noise-level-and-interference-sources)).
Under the recording link it offers the pass as **map files** (setting `geo_exports`, on by
default; they come with the capitals map): a **GeoTIFF** (latitude/longitude, WGS 84) to open in
QGIS or another GIS program, and a **KMZ** that lays the pass over the globe in Google Earth. **Compare two pictures** puts two of the
pass's pictures on top of each other, with a handle to drag across.

**Likes** (setting `image_likes`): every picture on a capture's page, and in the full-screen
viewer, has a heart. A visitor can like each picture once per browser; a second click takes it
back. The browser is told apart by a random cookie, and the station keeps only a hash of it, no
address. The totals show on the Captures and Best-of cards. One address can add at most 120 likes
an hour.

**Best of** (`/best`, linked from Captures and the footer): the three best Meteor passes of
each of the last 12 weeks by signal quality, the best one large.

### Statistics

`/stats`, in the menu: what the station's own history says, over 30, 90
or 365 days. Tiles for the passes, how many gave pictures, the best quality, the lowest pass that
still gave pictures and the longest run of days with pictures; each satellite's success rate and
average quality; a chart of quality against the pass's highest elevation (each dot a pass, linked
to it); half a year of days coloured by the day's best pass; the hours of the day; interference by
week; and the most-liked pictures. Passes the station never tried (it was off) and night passes of
a satellite that sends only daylight channels are left out.

### More on passes and captures

**Expected quality:** every pass still to come on the Passes list, Home and the
Satellites pass box shows "≈ N %", dashed: the average quality of the station's own Meteor passes at
that height over the last 60 days (that satellite's when it has 4 such passes, else both together).
Hover it for how many passes it comes from and how many of them gave pictures. Nothing shows until
there are 4 passes in that height band (15–25°, 25–35°, 35–50°, 50–70°, 70–90°).

**Link previews:** a capture's link pasted in Discord, WhatsApp, Telegram or a social site
shows that pass's picture, its satellite, time, elevation and quality.

**Download and share:** a capture's page has **All pictures .zip** (every picture and graph
of the pass in one file) and **Share** (the phone's share menu, or the link copied on a computer).

**The newest picture at a fixed address**, for another website, a home dashboard or a smart
display: `/latest/image` is always the picture of the best pass of the last 7 days (quality 50 % or
more, else the newest pass), `/latest/image?size=thumb` its small version, and `/latest` the same pass
as JSON (satellite, time, elevation, quality, `image`, `thumb`, `page`). Other sites may fetch them.

**Feed** (`/feed`): the newest captures as an Atom feed; add the station's address to a
feed reader (most find it from any page) to get each new pass with its picture.

Tap any image to open the viewer: zoom with the buttons, the wheel or a pinch, move
with a drag, and step through the pass's images with the arrows.

**Live log:** the log colours lines by level (red errors, amber warnings, blue info, grey debug);
the chips above it filter by level, and the box filters by text. **Follow** keeps the newest line
in view.

## The daily map

Every pass of a day is projected onto one map of the region around the station. Where passes
overlap they are blended with no visible seams: the pass that saw a spot nearer the middle of its
swath (where the picture is least stretched) counts most, fading into the next pass. With
`map_projection: gis` (the default) the map is cut to the day's passes and drawn
like the capitals map: a Lambert conic map with a red latitude/longitude grid, white coastlines,
orange borders, capitals in yellow and the station as a red cross. The time-lapse frames get the
same look over `animation_area`. `equal_earth` and `equirectangular` keep the older look
(SatDump's borders and green capitals over the whole region). There are two maps a day, in the
same style, so they look alike:

| Map | Composite | Channels | What you see |
|---|---|---|---|
| **Day** | MSA | 1 (0.6 µm) over SatDump's colour map of the Earth | Natural-coloured land and sea, white clouds |
| **Night** | MCIR | 4 (3.8 µm) over SatDump's colour map of the Earth | The same look, clouds seen without sunlight |

Days drawn before keep their old look until they are redrawn: `scripts/daily_map.sh --all`
redraws every day whose passes are still kept (2 days). To redo everything the station still has
data for in one go, use `./scripts/reprocess_all.sh` (see [Commands](#commands)).

**Capitals map** (setting `capitals_map`): every pass with a map also gets a picture of the whole
pass, MSA by day and MCIR at night. The look is set by `capitals_map_style`:
- `gis` (default): a Lambert conic map with a red latitude/longitude grid, white coastlines,
  orange borders, the capitals in yellow and your station as a red cross
- `classic`: north up, with the borders and the capital cities in green

Your label panel goes on it like on every other image. To draw a fixed area instead, set
`capitals_map_area` to "west east south north" in degrees (empty = the whole pass).

```
  7°W                                              63°E
61°N ┌──────────────────────────────────────────────┐
     │  Scandinavia                     Urals       │
     │        Europe                                │
     │                 ● station          Caspian   │   2800 × 2000 px
     │  Morocco          Mediterranean              │   0.025° per pixel
     │            Sahara             Arabia         │   ≈ 2.8 km per pixel
11°N └──────────────────────────────────────────────┘
```

- **When:** after every pass, in the background at low priority. A day's map is redrawn with
  each new pass, so it fills in during the day.
- **On the page:** each card shows the composite, the channels and the time span of its passes;
  each day shows the area, the scale and when it was last redrawn. The chips under a day link to
  the captures the maps are made of. **About these maps** at the top explains the colours. Days
  fold open and shut (the newest is open); a folded day shows its pass count and thumbnails.
- **Time-lapse:** each day also gets a video of its passes from 00:00 to 24:00 (local time) over
  `animation_area` (Greece), one frame per pass, MSA by day and MCIR at night like the daily
  maps (clouds over a colour picture of the Earth), so day and night frames look alike (`./scripts/animation.sh --redo --all` redraws the kept frames). It is redrawn with the day's maps. Its frames are kept a week, so a day can be
  rebuilt (`./scripts/animation.sh <date>`) after its products are gone.
- **Its data:** each pass's SatDump product (raw channels, line times, orbit) is kept for
  **2 days** in `/srv/satwx/audio/meteor/products`. A day older than that can't be redrawn, but its maps
  stay.
- **Passes left out:** the day lists every pass that is not on its maps under **Left off the maps**,
  linked to its capture, with the reason:
  - *the satellite's own clock was wrong*: its picture lines carry wrong times, so they can't be
    placed (the log gives the date the satellite sent)
  - *SatDump couldn't place it*: no map could be drawn for the pass, for example without orbit data
  - *the map's channels weren't sent*: the day map needs channels 1 and 2, the night map channel 4

  The pass's own pictures are not affected. Passes decoded before v1.12.1 are not listed.
- **Turn it off:** `daily_map: false` in `config/settings.yml`, then run the install.

## Running beside Raspberry-Downlink

[Raspberry-Downlink](https://github.com/holifo/raspberry-downlink), the sibling project for the
amateur satellites, is a project of its own. Both can
run on one Pi: each has its own folder, settings, pictures, web panel and passes, and they share
the RTL-SDRs (Meteor passes come first on a shared one). See [two projects](two_projects.md).

## Antenna rotator

With a rotator (any one Hamlib's `rotctld` drives), the station points the antenna at every pass:
it turns to the rise point a minute before, follows the satellite and parks afterwards. **Admin >
Rotator** shows where it points, moves it by hand (click the sky, then **Point**; **Park**; **Stop**)
and lists the coming passes it will follow; the Passes page shows a small sky while it follows one.
One rotator can be shared with Raspberry-Downlink, on this computer or another: when passes overlap, the
higher one gets it (both do when they share less than a minute), and you can choose which satellites use it at all. Settings in Admin > Settings, *Antenna rotator*; the whole story, and the
commands, in [rotator.md](rotator.md).

## Backups, alerts and a full disk

- **Backups**: set `backup_dir` to a mounted USB stick or share and the station backs up
  its database, settings and recent pictures every night; `scripts/restore.sh FILE` puts one back
  ([how](backups.md)).
- **Alerts:** every 10 minutes `scripts/alerts.sh` looks for trouble (failing passes, a missing
  receiver, a full disk, heat, under-voltage, old orbits, the HTTPS certificate). The Home tab shows
  it; with a Discord webhook it is posted too ([how](discord.md#alerts)).
- **Watchdog**: when no Meteor pass is scheduled for the next 18 hours or the orbits are
  old, the alerts check reschedules by itself (at most every 6 hours). Before each pass the station
  also checks that the RTL-SDR set for the Meteors is plugged in ([what happens if
  not](troubleshooting.md#the-rtl-sdr-in-the-settings-is-not-plugged-in)).
- **Full disk:** with `prune_disk_percent` (default 90) the oldest captures are deleted hourly
  whenever the image disk is fuller than that ([how](pruning.md)).

## Posting to Discord

The station can post every pass that made images to a Discord channel. It is off until you give it
a webhook.

```mermaid
flowchart LR
    P[Pass decoded] --> D[Capture saved<br/>on the site]
    D --> M[Message:<br/>satellite, time, elevation,<br/>direction, day/night, link]
    D --> I[Best images<br/>+ sky track]
    M --> W((Discord<br/>webhook))
    I --> W
    W --> C[Your channel]
```

**Turn it on**

1. In Discord: open the channel, then **Edit Channel → Integrations → Webhooks → New Webhook →
   Copy Webhook URL**.
2. On the Pi: `cd ~/raspberry-satwx && ./install_and_upgrade.sh`. An upgrade asks the Discord
   question once; later, answer `n` to "Keep these settings?" to reach it. Paste the URL, then give
   the web panel's address as seen from the internet (for the link in each post) or `-` for none.
3. Check it: `./scripts/push_discord.sh --test` posts a test message.

**What gets posted:** one message per pass, after the capture is on the site:

- satellite, local and UTC time, maximum elevation, direction, day or night, length
- station name and a link to the capture's page
- the best images: `discord_images` (default 2), chosen in the order of the day or night
  thumbnail list, then the image list
- the sky track (`discord_sky_track`)

Images over Discord's 10 MB limit are sent smaller. Only new passes are posted by themselves.

**Post earlier captures:** `./scripts/discord_post.sh -l` lists the newest 20 with their numbers.
Then post some with `./scripts/discord_post.sh 123 124`, the newest few with `--last 3`, or a whole
day with `--today` or `--day 2026-11-14`. It asks before posting (`-y` doesn't).

**Keep the webhook private:** anyone who has it can post in your channel. The install keeps it in
`config/settings.local.yml` (not in git); the log never shows it. If it leaks, delete the webhook in
Discord and make a new one.

**Turn it off:** run the install, answer `n` to "Keep these settings?" and `-` to the webhook
question.

More in [discord.md](discord.md).

## Commands

Run them on the Pi as your normal user (not with `sudo`).

| To… | Run |
|---|---|
| Update every Raspberry project on this computer | `station-update` (`--check` only looks) |
| Update only this one, by hand | `cd ~/raspberry-satwx && git pull && ./install_and_upgrade.sh` |
| Update scripts only (no install needed) | `cd ~/raspberry-satwx && git pull` |
| Change your station's answers | `./install_and_upgrade.sh`, answer `n` to "Keep these settings?" |
| Change the receiver | the same, pick it from the list, then `sudo reboot` ([receivers](receivers.md)) |
| Move a raspberry-noaa-v2 station over | `./scripts/tools/upgrade_from_noaa_v2.sh` ([how](upgrade_from_noaa_v2.md)) |
| Check the receiver's drivers | `./scripts/tools/verification_tool/verification.sh quick` |
| Build a SatDump package yourself (only for a release or processor without one in `software/`) | `./scripts/tools/build_satdump_deb.sh` ([Trixie](trixie.md)) |
| Point the antenna rotator, park it, stop it | `./scripts/rotator.sh goto 180 45`, `park`, `stop` ([rotator](rotator.md#commands)) |
| Find the best gain for each RTL-SDR | `./scripts/selftest.sh sweep`, then `status` ([gain](gain.md)) |
| See the image label with example values | `./scripts/testing/produce_annotation_image.sh /tmp/label.png` ([label](annotation.md)) |
| See the scheduled passes (local time) | `atq \| sort -k6,6n -k3,3M -k4,4n -k5,5` |
| Download orbits and reschedule now | `./scripts/schedule.sh -t` ([orbits](#orbits-tles)) |
| List the kept recordings | `./scripts/reprocess_meteor.sh -l` |
| Re-process recording number 2 | `./scripts/reprocess_meteor.sh 2` |
| Re-process all of them | `./scripts/reprocess_meteor.sh -y all` |
| Re-process the ones not on the site | `./scripts/reprocess_meteor.sh -a` |
| Redo everything still kept: recordings, daily maps, time-lapses | `./scripts/reprocess_all.sh` |
| Redraw a day's maps | `./scripts/daily_map.sh 2026-11-13` |
| Redraw every day that can be | `./scripts/daily_map.sh --all` |
| Make the time-lapse now | `./scripts/animation.sh` for today, `./scripts/animation.sh 2026-11-14` for one day, `--all` for every day it can (add `--redo` after changing the area) |
| Show a photo of your station on About | copy it to the Pi (`scp station.jpg pi@<pi-address>:~/`), then `./scripts/station_photo.sh ~/station.jpg "QFH on the roof"`; `--caption "…"` changes the caption, `--remove` takes it off, no argument shows what is set |
| Send a test post to Discord | `./scripts/push_discord.sh --test` |
| Post earlier captures to Discord | `./scripts/discord_post.sh -l` to list them, then `./scripts/discord_post.sh 123`, `--last 3` or `--today` |
| Follow the log | `tail -f /var/log/raspberry-satwx/output.log` (or open `/log`) |
| Check the orbit data | `grep -c 59051 ~/.config/satdump/satdump_tles.txt` (should be 1 or more) |

### Orbits (TLEs)

The station needs fresh orbit data (TLEs) for METEOR-M2 3 and M2 4
to know when to record and where the satellites are. `scripts/schedule.sh` gets them and then
schedules the passes. It runs by itself:

- at the end of every install or upgrade
- every night at 00:01, with a fresh download
- after every reboot; it also downloads whenever the orbit data is missing, broken
  or over a day old, so a first install whose download failed fixes itself at the next boot

The sources, in order: CelesTrak, then the TLE API, AMSAT's daily file and the SatNOGS DB. If
all of them fail, the previous orbits are kept.

| To… | Run (from `~/raspberry-satwx`) |
|---|---|
| Download new orbits and schedule the passes they add | `./scripts/schedule.sh -t` |
| Download new orbits and redo the whole schedule | `./scripts/schedule.sh -t -x` |
| See which source was used and why others failed | `grep -E "TLE\|orbit" /var/log/raspberry-satwx/output.log \| tail -20` |
| See when the orbits were last downloaded | `ls -l tmp/weather.txt tmp/orbit.tle` |
| Check the orbit data is complete | `grep -c "^1 5" tmp/orbit.tle` (should say 2) |
| See the scheduled passes | `atq`, or the Passes page |

If no source can be reached, check the Pi's internet and DNS: `getent hosts celestrak.org` must
print an address.

**Station photo:** the script turns the photo upright, shrinks it to 1600 px and removes all of
its metadata (camera details and any GPS position, since the About page is public) before it goes
on the page. It is kept in `/srv/satwx/images/station/`, which the clean-up of old images leaves alone.

**Re-processing** decodes a kept recording again, offline, and replaces the capture on the site
(new images, labels, graphs and a redrawn day map). Use it when a live pass failed after
recording, or after an update that changes the images. `-y` skips the "replace?" question.

## Settings worth knowing

Before installing on a Pi that does other jobs too, read
[what the install changes](install_changes.md).

Settings live in `config/settings.yml`; your install answers (station, location, receiver, gains,
web login, Discord webhook) are in `config/settings.local.yml` and win over it. After changing either, run
`./install_and_upgrade.sh`. Or use **Admin > Settings** in the web panel: it saves to the same
`settings.local.yml` and applies most settings at once ([how](admin_settings.md)).

**The clock.** Passes are scheduled to the second, so the station keeps its clock with ntpsec
(`ntp_server`, a pool by default). If your Pi already runs its own time service, chrony or
openntpd (for example a GPS stratum-1 NTP server), the install leaves it alone and does not
install ntpsec; `ntp_server` is then not used.

| Setting | Default | What it does |
|---|---|---|
| `meteor_m2_3_sat_min_elevation`, `meteor_m2_4_sat_min_elevation` | 15 | Lowest pass elevation scheduled (suits a QFH) |
| `days_to_schedule_passes` | 7 | How far ahead passes are scheduled |
| `keep_recordings` | 5 | How many `.cadu` recordings to keep (0 = none) |
| `keep_raw_recordings` | 0 | How many raw recordings to keep, to [decode a weak pass again](raw_recordings.md) (1.8 GB each; 0 = off) |
| `daily_map` | true | The daily map page and its maps |
| `map_capitals` | true | Capital cities' names on the map images and the daily map |
| `capitals_map_style` | gis | Each pass's capitals map: `gis` (Lambert conic, grid, white coasts, orange borders, yellow capitals, red station cross) or `classic` (north up, capitals in green) |
| `enable_animation` | true | A time-lapse of each day (00:00–24:00) with that day's maps on the Daily map page |
| `animation_area` | "19 30 34 42" | Time-lapse area: west east south north (degrees) |
| `map_projection` | gis | Daily maps and time-lapse: `gis` (Lambert conic, grid, coasts, borders, capitals), `equal_earth` (true areas) or `equirectangular` |
| `storage` | sd | What the Pi runs from, asked by the install. `sd`: each pass is decoded on a RAM disk to spare the SD card. `ssd`: no RAM disk |
| `delete_older_than_n` | 30 | Captures older than this many days are deleted |
| `flip_meteor_image` | true | Turn northbound passes the right way up |
| `channel_products` | true | Every extra image the channels a pass sends allow: with 1, 2, 3 (METEOR-M2 3 since 04/12/2026) a sharper natural colour, snow and ice, cloud phase and vegetation greenness; with 1 and 4 (METEOR-M2 4) a day cloud phase. Relative to each pass, not calibrated. See [Meteor](meteor.md) |
| `rain_images` | true | Rain images: SatDump "Rain Likelihood" composites from cloud-top temperature (only when the satellite sends calibration, which the METEORs don't at the moment), and for night passes a relative "Coldest cloud tops" image from channel 4. Estimates, not measurements |
| `enhance_images` | true | [Last touches to a pass's pictures](picture_enhancements.md): cloud detail, missing parts left dark, dark land brighter, light sharpening |
| `drop_dark_images` | true | Delete a pass's images made from a channel with no picture in it: at night channels 1-3 need sunlight, so MSA, AVHRR 221, Natural Color, ... come out white or yellow (the pictures are checked, so dawn and dusk passes keep theirs) |
| `annotation_width_percent` | 50 | Width of the station label, as a share of the image; its text is in `config/annotation/annotation.yml` ([label](annotation.md)) |
| `annotation_style` | light | The label's look: `light`, `dark`, `auto` (light by day, dark at night), `white`, `black` or `clear` ([label](annotation.md#choosing-a-look)) |
| `annotation_transparency` | 70 | How see-through the label's panel is, 0 (solid) to 100 |
| `annotation_background` / `…text_colour` / `…border_colour` | (style's) | `'#rrggbb'` to set the label's colours yourself |
| `meteor_daytime_enhancements` / `…nighttime…` | (lists) | Order of the images on a capture's page |
| `meteor_daytime_thumbnail` / `…nighttime…` | MSA / MCIR | Which image becomes the capture's card |
| `produce_spectrogram` | true | The spectrogram per pass |
| `live_preview` | true | A live picture of the frames decoded so far in the live decode panel (skipped on a Pi with fewer than 4 cores) |
| `receiver_type` | rtlsdr | The receiver, picked from a list by the install; the gain settings mean different things per receiver ([receivers](receivers.md)) |
| `rtltcp_address` | 127.0.0.1:1234 | With `receiver_type: rtltcp`: the computer running `rtl_tcp`, as host:port ([receivers](receivers.md#an-rtl-sdr-on-another-computer-rtl_tcp)) |
| `maintenance_reboot` | never | Reboot now and then in a gap between passes: `daily`, `weekly` or `monthly` (once the Pi has been up that long). Clears memory on a station that runs for months. `scripts/maintenance.sh status` says what it would do now |
| `maintenance_hour` | 3 | Local hour from which that reboot may happen; it waits up to six hours for 20 minutes with no pass, capture or install |
| `sdr_extra_options` | | More SatDump options for every capture, e.g. `--amp` (HackRF) or `--lna_gain 20` (SDRplay) |
| `station_title` | | Name in the station bar |
| `lang_setting` | en | Language for visitors who haven't picked one |
| `discord_webhook` | | Post each pass to Discord: asked by the install, kept in `settings.local.yml`; empty = off ([Discord](discord.md)) |
| `discord_site_url`, `discord_images`, `discord_sky_track` | , 2, true | Link to the capture in the post, how many images, the sky track |
| `discord_alerts`, `discord_weekly` | true | Station alerts and the Monday summary, with a webhook ([Discord](discord.md#alerts)) |
| `geo_exports` | true | Each pass with a map also as a GeoTIFF and a KMZ (needs `capitals_map`) |
| `image_likes` | true | Visitors can like pictures, once per browser |
| `sdr_gains` | | Gain per receiver; wins over the Meteors' own gains ([gain](gain.md)) |
| `rotator_enable` and the other `rotator_…` | false | Point an antenna rotator at every pass ([rotator](rotator.md)) |
| `prune_disk_percent` | 90 | Delete the oldest captures when the image disk is fuller than this ([pruning](pruning.md)) |

`PARALLEL_JOBS` in `~/.raspberry-satwx.conf` (default: the number of CPU cores) limits how many
images or map layers are processed at once; set it to 2 if the Pi ever runs short of memory.

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| A capture has no map overlay, no MCIR, no projections; the log says `No Ephemeris or TLE` | SatDump had no orbit (CelesTrak and all three backups were unreachable) | Check the orbit data (see [Commands](#commands)); `./scripts/schedule.sh -t`, then re-process the pass |
| The log shows SatDump's `Failed getting TLEs. Retrying...` for minutes and the recording starts late | SatDump's own TLE download (the install turns it off) couldn't reach CelesTrak | Run `./install_and_upgrade.sh`; it sets this in `~/.config/satdump/settings.json` |
| A pass has pictures but no map, and the log says the satellite's `own clock was wrong this pass` | The satellite stamped its picture lines with wrong times, so they can't be placed | Nothing to fix at the station: the pictures are kept, and the Daily page lists the pass as left out |
| A night pass is grey noise in AVHRR 221 | Visible channels see nothing at night | Look at the 3.9 µm image |
| A pass is mostly noise at a good elevation | The satellite sent corrupt data | Watch the next passes of that satellite |
| No pass appears after its time | Missed or still processing | Open `/log`; red lines show what went wrong |
| The passes map shows no satellites | No orbit data in the web panel | `./scripts/schedule.sh -t` |
| Passes appear only some minutes after a boot | The station waits, up to ten minutes, until the time is set from the network | Nothing; if it takes the full ten minutes each time, check `timedatectl` |
| No passes scheduled after a new install | The orbit download at the end of the install failed | `./scripts/schedule.sh -t` (see [orbits](#orbits-tles)); a reboot also fixes it |
| The daily map is missing a pass | The list under that day's maps gives the reason ([passes left out](#the-daily-map)); right after a pass the maps may still be drawing | If it isn't listed, re-process it within 2 days |
| `git pull` asks for a password or says 403 | The folder was cloned from a private copy of the project | Use the deploy key or access token set up for that copy |
| No Discord post after a pass | No webhook, a wrong one, or Discord refused it | `./scripts/push_discord.sh --test`; the log says `Discord post failed (HTTP …)` with Discord's reason. 401/404: make a new webhook and give it to the install |
| The install stops at "SDRplay licence accepted" | SDRplay's API needs its licence accepted | Run the install, answer `n` to "Keep these settings?" and `y` at the licence question |
| SDRplay: SatDump says it can't open the device | The `sdrplay` service isn't running | `sudo systemctl restart sdrplay`; `sudo systemctl status sdrplay` |
| A new receiver isn't found after changing it | The old kernel driver still holds it | `sudo reboot` |
| The install stops at step 1 with "No SatDump package for trixie" | No SatDump package for this release in `software/` yet | `./scripts/tools/build_satdump_deb.sh` once ([Trixie](trixie.md)) |
| The install stops at step 1 | A capture is running, or a tracked file was edited on the Pi | Wait for the pass; `git status` shows the edited file |

More in [troubleshooting.md](troubleshooting.md).

## Files and paths

| What | Where |
|---|---|
| Code, database, settings | `~/raspberry-satwx` (`config/`, `db/panel.db`) |
| Shell settings made by the install | `~/.raspberry-satwx.conf` |
| Log | `/var/log/raspberry-satwx/output.log` |
| Pass pictures | `/srv/satwx/images/meteor/<SAT>/<date>/`, `/srv/satwx/images/geo/<SAT>/<date>/` (thumbnails the same under `/srv/satwx/images/thumb/`); see [folders](folders.md) |
| Daily maps | `/srv/satwx/images/daily/meteor` (`<date>-day.jpg`, `<date>-night.jpg`, `<date>.json`) |
| Daily time-lapses | `/srv/satwx/images/daily/meteor/timelapse` (`<date>.webm`, `.mp4`, `.jpg`, `.json`); frames in `/srv/satwx/images/daily/meteor/frames` (7 days) |
| Status files for the live panels | `/srv/satwx/images/live` |
| Meteor recordings | `/srv/satwx/audio/meteor/*.cadu` |
| Products for the daily map | `/srv/satwx/audio/meteor/products` (2 days); why a pass was left out in `products-skipped` (3 days) |
| Band scans | `/srv/satwx/scans` (not served by the web server) |
| Orbits | `~/raspberry-satwx/tmp/orbit.tle`, `~/.config/satdump/satdump_tles.txt` |
| Web panel | `/var/www/satwx` |
