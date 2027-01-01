# Where the station keeps its files

Every file has a place by **category** (meteor, geo, hrpt), then by **satellite** and by **day**, so no folder fills up with
thousands of pictures and a file browser shows them in order.

```
/srv/satwx/images/                              pictures (served by the web panel at /images/)
├── meteor/
│   ├── METEOR-M2-3/2026-12-03/            one pass's pictures: METEOR-M2-3-20261203-072921-*.jpg/png
│   └── METEOR-M2-4/2026-12-03/
├── geo/
│   └── ELEKTRO-L5/2026-12-03/             one full disk's channels and composites
├── hrpt/
│   └── METOP-B/2027-01-02/                one HRPT pass's pictures (docs/hrpt.md)
├── thumb/                                 the thumbnails, in the same folders
│   ├── meteor/METEOR-M2-3/2026-12-03/
│   └── geo/ELEKTRO-L5/2026-12-03/
├── daily/
│   ├── meteor/                            the weather daily maps (<date>-day.jpg, -night.jpg, .json)
│   │   ├── thumb/
│   │   ├── timelapse/                     the daily time-lapses (.webm, .mp4, poster, .json)
│   │   └── frames/                        time-lapse frames (kept 7 days)
├── live/                                  small status files the web panel reads while passes run
│                                          (live.json, geo.json, hrpt.json, sdr.json, rotator.json, update.json…)
└── station/                               the station photo (About page)

/srv/satwx/audio/                               recordings (download links at /recordings/)
├── hrpt/                                  HRPT frames (.cadu, the newest hrpt_keep_frames)
└── meteor/                                Meteor frames (.cadu, the newest keep_recordings)
    ├── raw/                               raw recordings (keep_raw_recordings, not served)
    ├── products/                          what the daily map is drawn from (2 days)
    └── products-skipped/                  why a pass was left off the daily map (3 days)

/srv/satwx/scans/                         band scans (Admin > Band scan, not served)
```

The database stores each capture's place as a path below `/srv/satwx/images` (for example
`meteor/METEOR-M2-3/2026-12-03/METEOR-M2-3-20261203-072921`), so moving the files and the
captures together keeps every page working.

## Upgrading from an older version

Step 5 of `install_and_upgrade.sh` runs `scripts/tools/sort_files.py`, which moves the pictures
of every capture (and any left without one) into these folders, updates the database, and moves
the daily maps, time-lapses and status files. It does nothing once everything is in place. To see
what it would do, or to run it by hand:

```bash
cd ~/raspberry-satwx
python3 scripts/tools/sort_files.py /srv/satwx/images db/panel.db --dry-run
python3 scripts/tools/sort_files.py /srv/satwx/images db/panel.db
```


## Pruning

`prune_older_than.sh` and `prune_oldest.sh` delete every file of a pruned capture (pictures and
thumbnails) and then the satellite and day folders left empty.
