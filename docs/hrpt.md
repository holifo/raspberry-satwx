# HRPT with a tracking dish (extra)

The polar weather satellites also send their pictures on **1.7 GHz in full resolution** (about 1 km
per pixel, every channel at 10 bits). That is HRPT, or AHRPT on the MetOps. It needs a dish that follows the
satellite across the sky, so this builds on the [antenna rotator](rotator.md).

> [!IMPORTANT]
> **Not yet tried on a real dish.** It was built and tested with simulated MetOp and Meteor signals:
> scheduling, recording, decoding, the pictures, the map and the rotator's aim all work there. If you have the
> hardware, please try it and say how it went in the project's GitHub issues, also when it works.

The Meteor LRPT passes on 137 MHz are not affected: the dish has its own receiver, so both can record at once.

## The satellites

| Setting | Satellite | Sends | What you get |
|---|---|---|---|
| `METOP-B` | MetOp-B | AHRPT 1701.3 MHz | AVHRR pictures (visible and infrared), MHS microwave |
| `METOP-C` | MetOp-C | AHRPT 1701.3 MHz | the same |
| `M2-4` | METEOR-M2 4 | HRPT 1700.0 MHz | MSU-MR, all six channels at once |
| `M2-3` | METEOR-M2 3 | HRPT 1700.0 MHz | last reported off: check that it is sending |

State of January 2027. NOAA's HRPT ended with its satellites in 2025, and FengYun-3 D to H send only in
X-band (7.8 GHz), which this does not receive.

## What you need

- **A dish of 80 cm to 1.2 m** on an azimuth/elevation rotator that Hamlib drives. A mesh or grid dish is easier
  on the rotator in the wind.
- **A feed for 1.7 GHz, left-hand circular** (the satellites send right-hand, the dish turns it round): a helix of
  about 5 turns is the usual one.
- **An LNA with a filter right at the feed**, such as a "GOES" one for 1.69 GHz. Power it with `hrpt_bias_tee` or its own supply.
- **A receiver of its own**, not the one the Meteors or the geostationary dish use:

| Receiver | Meteor HRPT | MetOp AHRPT |
|---|:---:|:---:|
| Airspy Mini, Airspy R2 | ✓ | ✓ |
| HackRF, SDRplay, MiriSDR | ✓ | ✓ |
| RTL-SDR | ✓ | – (too narrow: a MetOp needs 4 MS/s or more) |

- **A computer with some power.** A MetOp at 6 MS/s is real work while it records: a Raspberry Pi 5 or a PC. An RTL-SDR on
  another computer (`rtl_tcp`) is not supported here. Making the pictures takes some minutes and up to 2 GB of disk for a while.

## Set it up

1. Set up the [rotator](rotator.md) and check in Admin > Rotator that it turns the right way.
2. In **Admin > Settings > HRPT dish**: the satellites (for example `METOP-B METOP-C M2-4`), the receiver and the gain.
3. Run `./install_and_upgrade.sh` once: it installs what the receiver needs and schedules the passes.
   (For an SDRplay, `sdrplay_licence_accepted: true` must be in `config/settings.local.yml`.)
4. **Aim it at the sun.** On a clear day press **Sun** in Admin > Rotator: when the aim is right, the shadow of the feed
   falls on the middle of the dish. Correct it with *Azimuth correction* and *Elevation correction* (Antenna rotator
   settings) and press Sun again. Do this before the first pass: at 1.7 GHz a 1 m dish sees only some 12° of sky, and a few
   degrees off costs most of the signal.

With *Satellites that use it* (`rotator_sats`) empty, the rotator now follows the HRPT satellites only. To follow others
too, list them all, with dashes for spaces: `METOP-B METOP-C M2-4-HRPT METEOR-M2-3`.

## The settings

| Setting | Default | What |
|---|---|---|
| `hrpt_sats` | empty | The satellites; empty = off |
| `hrpt_receiver` | airspy_mini | The dish's receiver |
| `hrpt_sdr_device` | empty | Its serial number, when two of a kind are plugged in |
| `hrpt_gain` | 18 | In the receiver's own range: Airspy 0-21, RTL-SDR 0-49, HackRF 0-102, SDRplay 20-59 |
| `hrpt_bias_tee` | false | Power the LNA through the cable |
| `hrpt_min_elevation` | 25 | Only passes that climb at least this high |
| `hrpt_start_elevation` | 5 | Record while the satellite is above this |
| `hrpt_aim_step` | 0.5 | Degrees the satellite moves before the rotator is told again |
| `hrpt_aim_ahead` | 0.5 | Seconds ahead of the satellite the rotator is sent, to make up for its lag |
| `hrpt_keep_frames` | 0 | Keep the decoded frames (`.cadu`) of the newest N passes, to process again with SatDump |
| `rotator_el_offset` | 0 | Elevation correction of the rotator |

## What happens on a pass

- Where two HRPT passes overlap, the higher one is recorded; the Passes page shows the other as not scheduled.
  A Meteor's LRPT pass is recorded beside it.
- During the pass the Passes page shows the signal and the decoder's lock, and the rotator's box how far off the
  satellite the dish points. The log has the average and the largest error afterwards.
- Afterwards come the composites (by day the visible and infrared ones, at night the infrared ones only), the map with borders and
  capitals, GeoTIFF and KMZ, and the microwave pictures of a MetOp. They are on the Captures page under **HRPT**, in
  `/srv/satwx/images/hrpt/<SAT>/<date>/`.
- HRPT passes are not in the daily maps, nor in the Meteors' statistics.

## When it doesn't work

| You see | Look at |
|---|---|
| *The dish's receiver could not be used* | The Live log says which: none found, shared with the Meteors, or too narrow for the satellite |
| *The rotator followed another, higher pass* | Shared rotator: see [who gets it](rotator.md#sharing-it) |
| No signal at all | The LNA's power, the feed's polarisation (left-hand) and the sun check |
| A signal that comes and goes | The aim: compare the error in the log with your dish's beam; raise `hrpt_aim_ahead` for a slow rotator |
| A gap in the middle of a very high pass | Near the zenith the azimuth has to turn faster than most rotators can: a few seconds are lost. *Elevation up to* 180 helps on rotators that can |
