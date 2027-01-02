# The sibling projects: Raspberry-SatWX, Raspberry-Downlink and Raspberry-AeroLink

Until December 2026 one project, **Raspberry-Downlink** (v2.x), recorded everything: the Meteor
weather satellites, a geostationary dish and the amateur satellites. It is now two, and a third,
Raspberry-AeroLink, listens to aircraft:

| Project | Records | Repository |
|---|---|---|
| **Raspberry-SatWX** | Meteor-M LRPT (137.9 MHz), polar HRPT (1.7 GHz, on a tracking dish), a geostationary satellite's LRIT / HRIT (1.7 GHz, on a dish) | [holifo/raspberry-satwx](https://github.com/holifo/raspberry-satwx) |
| **Raspberry-Downlink** | The amateur satellites (see its own README) | [holifo/raspberry-downlink](https://github.com/holifo/raspberry-downlink) |
| **Raspberry-AeroLink** | Aircraft data messages: VDL Mode 2 (near 137 MHz) and classic ACARS (near 131 MHz) | [holifo/raspberry-aerolink](https://github.com/holifo/raspberry-aerolink) |

Each one is a complete station: install only the one you want, on its own Pi, or several on the
same Pi.

## On their own Pis

Nothing to set up: each project uses its own RTL-SDRs and knows nothing of the other.

One thing they can share across two computers: an **antenna rotator**. Plugged into one of them,
it is driven by `rotctld` there; each project points at that computer and at the other's web panel,
and the higher pass gets it when two overlap by a minute or more ([rotator.md](rotator.md)).

## Both on one Pi

Install both, one after the other, each from its own clone:

```bash
cd ~ && git clone https://github.com/holifo/raspberry-satwx && cd raspberry-satwx && ./install_and_upgrade.sh
cd ~ && git clone https://github.com/holifo/raspberry-downlink && cd raspberry-downlink && ./install_and_upgrade.sh
```

They stay out of each other's way:

| | Raspberry-SatWX | Raspberry-Downlink |
|---|---|---|
| Folder | `~/raspberry-satwx` | `~/raspberry-downlink` |
| Settings | `~/.raspberry-satwx.conf` | `~/.raspberry-downlink.conf` |
| Pictures and recordings | `/srv/satwx/images`, `/srv/satwx/audio` | `/srv/images`, `/srv/audio` |
| Log | `/var/log/raspberry-satwx/output.log` | `/var/log/raspberry-downlink/output.log` |
| Web panel | nginx site `satwx` (`/var/www/satwx`); port 8080 when the other has 80 | nginx site `default` (`/var/www/wx-new`) |
| Scheduled passes | its own `at` jobs and database | its own `at` jobs and database |
| Cron jobs | named `Raspberry-SatWX: …` | Raspberry-Downlink's own |
| Antenna rotator | one `ground-station-rotctld` service for both, on the computer it is plugged into | the same service |

`station-update` updates every project on the computer, one after the other (`--check` only looks).

The setup questions suggest a free web panel port; HTTPS (`tls_auto`) and a Cloudflare Tunnel are
set up per project, each with its own name and port.

### The RTL-SDRs

Both projects run as the same user and meet in `~/.ground-station`:

- `claims-satwx.json`, `claims-downlink.json`: the dongles (serial numbers) each one records with.
  Each picks its own automatically from the rest, or by serial in its settings.
- `satwx-passes.json`: the Meteor passes Raspberry-SatWX has scheduled, and its dongle.
  `satwx-live.json`: a Meteor recording holding that dongle now.
- `holds/<pid>`: a Raspberry-Downlink recording (or Raspberry-AeroLink's decoder) on
  Raspberry-SatWX's dongle.
- `downlink-passes.json`: Raspberry-Downlink's scheduled passes, which reboots and updates wait for.
- `recording/<project>-<pid>.json`: a pass being recorded now, and `site-<project>.json`: each web panel's address.
  From them each web panel's Home and Live log show the other's running recording and link to it. From home the link
  uses the same address with the other's port; from outside it uses the other's `web_server_name` or Cloudflare hostname, so set
  that in its settings. Without one the recording is shown without a link.
- `satwx-scan.json`: a band scan, self-test or gain sweep using a dongle now.
- `installed-<project>`: the version each install last finished, for `station-update`.

With two dongles there is nothing to share: one for the Meteors (and the dish, if any, on a third),
one for Raspberry-Downlink. Give each its own antenna, or share one through an LNA and a proper
splitter, not a plain Y cable ([why](hardware.md#one-antenna-two-dongles)). When Raspberry-Downlink is set to borrow the Meteor dongle and antenna
between Meteor passes, its recording is cut short or skipped before a Meteor pass, and a Meteor pass
that starts stops it (Meteor passes come first, as they always did). Raspberry-SatWX's Live log and
settings show Raspberry-Downlink's dongle as "Raspberry-Downlink".

### Raspberry-AeroLink on the same Pi

[Raspberry-AeroLink](https://github.com/holifo/raspberry-aerolink) listens to aircraft data messages
(VDL Mode 2, near 137 MHz) on the Meteor dongle and antenna between the passes. It reads
`satwx-passes.json` and lets go of the dongle two minutes before each Meteor pass; if it is still
there when the pass starts, Raspberry-SatWX ends its decoder. Band scans, self-tests and gain sweeps
ask for the dongle and get it within a few seconds.

Maintenance reboots, re-processing and band scans wait for both projects' passes.

## From Raspberry-Downlink v2.x

A Pi that ran Raspberry-Downlink v2.x (everything in one project) keeps everything:

- Updating Raspberry-Downlink to v1.0.0 (its releases start again at 1.0.0, tagged
  `sep-1.0.0`, since its old v1.x tags exist) installs Raspberry-SatWX beside it when the
  station records the Meteors or a dish.
- Raspberry-SatWX's install then brings the weather part over, once
  (`scripts/tools/import_from_downlink.py`): the settings (station, receiver, Meteor, dish, labels,
  maps, admin login), the Meteor and geostationary captures (database rows, pictures, recordings,
  daily maps, time-lapses) and the station photo. Raspberry-Downlink's database is copied to
  `panel.db.before-satwx-<date>` first. Meteor and the dish are then switched off in
  Raspberry-Downlink, and its Meteor jobs removed.
- Raspberry-SatWX's web panel gets a port of its own (8080 when Raspberry-Downlink has 80). Open
  it in the router, or reach it through a Cloudflare Tunnel, if it should be seen from outside.

Removing one project (its `~/.sw1_utils/sw1_uninstall.sh` or `~/.rd1_utils/rd1_uninstall.sh`)
leaves the other one and the software both use (nginx, PHP, predict, the RTL-SDR driver).
