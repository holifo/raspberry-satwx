# Raw recordings, and decoding a pass again

SatDump decodes a Meteor pass live and keeps only what it understood. When interference or a late
lock spoils a pass, nothing is left to try again with. With `keep_raw_recordings` the station also
keeps **everything the RTL-SDR heard** during a pass, so a weak one can be decoded a second time.

| Setting (Admin > Settings, Meteor satellites) | |
|---|---|
| `keep_raw_recordings: 3` | Keep the newest 3 passes **and** the newest 3 weak ones (quality under 60 %). `0` = off |

- **Size:** about 2 MB a second, 1.8 GB for a pass of 15 minutes; with 3, up to about 11 GB.
- **Use an SSD or a hard disk.** A dozen passes a day write about 20 GB, too much for an SD card, so
  a new station has it off.
- The station leaves 5 GB free: with less room the pass is received as always, without a raw copy.
- Only for an RTL-SDR plugged into the station, not `rtl_tcp` or other receivers.
- The files are in `/srv/satwx/audio/meteor/raw`, which the web panel can't serve.

## Decode again

On the pass's page press **Decode again** (shown when you are signed in to Admin), or on the station:

```bash
~/raspberry-satwx/scripts/redecode_meteor.sh                                  # the raw recordings there are
~/raspberry-satwx/scripts/redecode_meteor.sh METEOR-M2-4-20261230-121224      # decode one again
```

It takes some minutes, at low priority, and waits for passes. It:

1. finds the narrow lines that stayed on one frequency all pass (interference made near the
   station) and takes them out, which live decoding can't do;
2. decodes the result with three settings of SatDump's tracking loop, and the untouched recording once;
3. keeps the try with the most good frames. When that beats the live decoding by more than 2 %, its
   pictures replace the old ones under the same link; otherwise nothing changes.

The signal numbers on the page (quality, SNR) stay those of the live pass: they describe the
reception.

## How the copy is made

SatDump 1.2.3 can decode live or record, not both. `scripts/tools/rtl_tee.c`, a small library built on
the station at the first pass, sits between SatDump and the RTL-SDR driver and writes a copy of the
samples. SatDump, its settings and the samples it gets are unchanged, and a slow disk costs the copy
samples, not the reception (the log then says how many: `rtl_tee: … bytes written, … lost`).
