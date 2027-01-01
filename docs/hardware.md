# Hardware

What a station needs, and what has been seen to work.

## Raspberry Pi

- **Raspberry Pi 4 or 5** with 2 GB or more is the comfortable choice. A Pi 3 B+ works too, more
  slowly (the daily maps and time-lapses take longer, and two recordings at once keep it busy).
  The live pictures on the Passes page need 4 CPU cores.
- 64-bit Raspberry Pi OS **Bookworm** or **Trixie**.
- A proper power supply (the official one): SDR dongles draw a lot, and under-voltage
  (`Under-voltage detected!` in `dmesg`) gives dropped samples and failed passes.

## Storage

An SD card from a known brand works; the station then keeps its scratch work on a RAM disk
(`storage: sd`). An SSD on USB is faster and lasts longer (`storage: ssd`). Images and recordings
go to `/srv`; the [pruning](pruning.md) settings keep it from filling up.

## Receiver

An **RTL-SDR** (an RTL-SDR Blog V3 or V4 is a safe choice). Airspy, HackRF, SDRplay and MiriSDR
receivers work for the Meteors too ([receivers](receivers.md)). A geostationary dish needs a
receiver of its own ([geostationary](geostationary.md)); the amateur satellites are
[Raspberry-Downlink](https://github.com/holifo/raspberry-downlink)'s.

## Antennas

| For | Antenna |
|---|---|
| METEOR-M2 (137.9 MHz) | a QFH or a V-dipole for 137 MHz |
| A geostationary satellite's LRIT / HRIT (1.7 GHz) | a 60 cm-1 m dish with a 1.7 GHz feed and LNA |
| The polar satellites' HRPT (1.7 GHz) | an 80 cm-1.2 m dish on a rotator, with a 1.7 GHz feed and LNA ([HRPT](hrpt.md)) |

QFH building guides: [John Coppens' QFH calculator](http://jcoppens.com/ant/qfh/index.en.php).

## In the antenna line

- An **LNA** near the antenna (for example a Nooelec SAWbird, powered on its own or by the
  dongle's bias tee: `meteor_m2_3_enable_bias_tee`) helps a lot with long cables.
- A 137 MHz **SAW filter** or filtered LNA blocks strong signals around it. With Raspberry-Downlink
  on the same Pi, keep it off the dongle Raspberry-Downlink records with.
- An **FM notch filter** helps near FM broadcast transmitters. **Admin > Band scan** shows
  what is around ([band scan](band_scan.md)).
- Low-loss coax (RG-6, LMR-240 or better) for runs over a few metres.

## One antenna, two dongles

Don't join two dongles to one antenna with a plain SMA **Y cable** or T piece:

- **The dongles hear each other.** An RTL-SDR leaks its own oscillator and clock harmonics back out
  of its antenna socket. Through a Y they go straight into the other dongle, and show up in its band
  as steady, equally strong lines, often evenly spaced. One inside the Meteor signal (137.84-137.96
  MHz) is enough to spoil the decode.
- **It is not a splitter.** Each dongle sees about 25 Ω instead of 50 Ω: reflections and 3-6 dB
  lost, which a QFH without an LNA can't spare.
- **DC goes everywhere.** A bias tee on one dongle feeds the other dongle's input too, and a QFH or
  J-pole is a DC short.

Use instead:

1. A **wideband LNA at the antenna** (it makes up for the splitter's loss; a 137 MHz SAW-filtered
   one would cut off the other dongle's bands).
2. A proper **2-way splitter** (a power divider with about 20 dB isolation between its outputs), so
   neither dongle reaches the other.
3. Bias tee power from **one** dongle only, through the splitter's DC-pass port, or a separate
   power injector.

To check whether a Y is the trouble: unplug the second branch and run the same Meteor-band scan
(**Admin > Band scan**). Lines that go away came from the other dongle.
