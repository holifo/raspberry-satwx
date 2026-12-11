# Two RTL-SDRs

The Meteors need one RTL-SDR. A second one is for the geostationary dish, or for
[Raspberry-Downlink](https://github.com/holifo/raspberry-downlink) on the same Pi (the amateur
satellites). This page shows how to tell the dongles apart and which settings decide what each one
records.

## 1. Give each dongle its own serial number

Two dongles of the same make often have the same serial number (`00000001`), and the order in
which the Pi finds them can change after a reboot. Give each one its own serial, one at a time,
with only that dongle plugged in:

```bash
rtl_test -t                  # lists the connected dongles: index, maker, model, SN
rtl_eeprom -s 1              # this one becomes serial 1 (answer y), then unplug and replug it
```

Then plug in the second dongle alone, run `rtl_eeprom -s 2` and replug it. With both plugged in,
`rtl_test -t` should show `SN: 1` and `SN: 2` (or `00000001` and `00000002`).
`./scripts/switch.sh` lists them the same way, with what each one records.

## 2. Tell the station which is which

```bash
cd ~/raspberry-satwx
python3 scripts/tools/settings.py set use_device_string true
python3 scripts/tools/settings.py set meteor_m2_3_sdr_device_id 1    # the Meteor dongle
python3 scripts/tools/settings.py set meteor_m2_4_sdr_device_id 1
python3 scripts/tools/settings.py set geo_sdr_device 2               # the dish's dongle, if there is one ("" = the other one)
./install_and_upgrade.sh
```

- `use_device_string: true` makes SatDump open the Meteor dongle by its serial. A short serial
  is fine: `1` finds `00000001`. A number that is no dongle's serial is read as an index.
- `geo_sdr_device` can be left empty: the dish then takes the first dongle the Meteors (and
  Raspberry-Downlink on the same Pi) don't use. It also takes an index (`1`), a serial, or part of
  the model name (`Blog V4`).

The same settings are on **Admin > Settings**.

## 3. Which satellites record on which dongle

| What | Dongle |
|---|---|
| METEOR-M2 3 and M2 4 (137.9 MHz) | the Meteor dongle |
| The geostationary satellite (1.7 GHz) | the dish's dongle (`geo_sdr_device`) |
| Raspberry-Downlink on the same Pi | its own dongle; its 2 m satellites may borrow the Meteor dongle around the Meteor passes (its `sdr_2m: meteor`), and a Meteor pass stops them ([two projects](two_projects.md)) |

## 4. If a dongle is missing

The choice is made when passes are scheduled and again when each pass starts. With a dongle
unplugged, the **Live log** shows it missing in its SDR card.

See also: [receivers](receivers.md), [geostationary](geostationary.md), [two projects](two_projects.md).
