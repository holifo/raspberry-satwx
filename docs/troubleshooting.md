If you're running into issues, there are some steps you can follow to troubleshoot. Worst case, run the support
script, `~/raspberry-satwx/support.sh`, and paste its output (also saved to `support.log`) into a
[GitHub issue](https://github.com/holifo/raspberry-satwx/issues). The station's own guide has a
[troubleshooting table](USER_GUIDE.md#troubleshooting) for the common cases, including Discord posts.

# Log Output

The `at` jobs log their output and you will receive a linux mail in the `pi` user's mailbox with the script
results after the pass and processing completes (unless `disable_at_mail` is on). Use the `mail` application on the command line to view the mail
messages and investigate the log outputs for any indications of errors.

In addition, all detailed log output is now captured in the directory `/var/log/raspberry-satwx/` as well - check
the `output.log` files in this directory for detailed capture and processing information!

# USB Access Permission

If you inspect the mail output from your scheduled runs and see a message related to the following, it likely means
the udev rules put in place by the installer are not active (likely because you have not activated them or, more
specifically, rebooted your Pi after the initial installation). An error will look similar to the following:

```bash
Using device 0: Generic RTL2832U OEM
usb_open error -3
Please fix the device permissions, e.g. by installing the udev rules file rtl-sdr.rules
Failed to open rtlsdr device #0.
```

If you see the above, the best way to handle this is to reboot your Pi so the udev rules put in place by the installer
are activated and any other items requiring the reboot are sufficiently "kicked" for the next pass.

# Reception

The first thing to test is reception, which will validate that the antenna, reception line, reception hardware, and
software are all working correctly. There is a [scripts/testing/test_reception.sh](../scripts/testing/test_reception.sh)
script that can be used to perform broadcast FM capture, allowing for tuning and adjustments. To use this, SSH to your
Raspberry Pi and perform the following:

```bash
cd $HOME/raspberry-satwx/

# specify a frequency to use with the script
./scripts/testing/test_reception.sh 90.3
```

Then, open another terminal either on the Raspberry Pi or on another device that can reach the Pi (on the network)
and perform the following:

```bash
# replace <raspberry_pi_ip> with the IP of your Raspberry Pi
ncat <raspberry_pi_ip> 8073 | play -t mp3 -
```

The frequency used for the `test_reception.sh` script should be heard and can be used for tuning. If you're not hearing
anything, it's possible one of several things is wrong such as driver installation, USB configuration, etc. and a Google
search is likely your next best bet.


If you just want to hear from the pi itself you can plug in headphones to the pi and enter:

```rtl_fm -f 97.3e6 -M wbfm -s 200000 -r 48000 - | aplay -r 48000 -f S16_LE```

Replace 97.3 with a strong local FM station. If you have an FM trap or LNA you may need to remove them from the antenna feed.

# Noise level and interference sources

If you experience strange interference patterns or otherwise a bad reception, it may come from strong FM radio stations,
PC switch-mode power supplies, or nearly anything else. **Admin > Band scan** looks at a band for 2 to 60 minutes with
`rtl_power` and draws a waterfall and an average/peak spectrum with the strongest signals named, on the Meteor band, the
geostationary L-band, the whole VHF range, FM broadcast or a range you set ([how](band_scan.md)). It never runs over a scheduled pass:
a pass that starts stops it, and the partial scan is still drawn.

[Reading a Meteor-band scan](band_scan.md#reading-a-meteor-band-scan) explains the usual lines and how to find
where steady ones come from. Two dongles on one antenna through a plain SMA Y cable are a common cause:
see [one antenna, two dongles](hardware.md#one-antenna-two-dongles).

**Each pass is checked too:** the spectrum recorded during every Meteor pass is searched
for narrow lines that stay on one frequency for most of the pass. The capture page lists them under
**Steady lines heard** (red when one sits inside the signal, 137.84–137.96 MHz), the one-line
diagnosis at the top of the page says when one probably spoiled the pass, and **Admin > Reception >
Interference** sums them up over the last 30 days: a line heard on most passes comes from the
station itself.

# Why a pass went wrong

Every capture page starts with one line that says what most likely happened, from the
numbers the station measured: no data from the receiver, a night pass (the daylight channels are
dark), interference inside the signal, many steady lines at a high gain (overload), a low pass, no
signal at all on a high pass (antenna or cable), a weak signal, gaps, or a good pass.

# The RTL-SDR in the settings is not plugged in

Before each Meteor pass the station checks that the RTL-SDR named in Admin > Settings is
connected. When it isn't but exactly one other RTL-SDR is (not Raspberry-Downlink's), the
pass uses that one and the log says so with a WARN; set the right serial to make it go away. With
none to use, the pass is skipped, the Passes page says "No receiver", and the Home tab (and
Discord, with alerts on) says so. `python3 scripts/tools/rtlsdr_list.py` lists the dongles with
their serials.

# Schedule

This project uses [crontab](https://crontab.guru/) to schedule pass collections. To view the schedule of the scheduler,
run `crontab -l`, which will show the frequency of scheduling using the `schedule.sh` script (by default, midnight each
day). This script also downloads the kepler elements from the internet and creates [at](https://linux.die.net/man/1/at)
jobs for each pass of the coming days (`days_to_schedule_passes`, 7 by default).
With an [antenna rotator](rotator.md) each pass has a second job, a minute earlier, that points the antenna.

To view the jobs created for each of the passes, execute the `atq` command. This will list all of the jobs and their
respective job ID. You can get specific details about the job (such as the command being executed) by running
`at -c <job_id>`, where `<job_id>` is the ID of the job from the `atq` command you wish to inspect. The time listed is the
start time of the pass.

`atrm <job_id>` will remove a pass.

When no Meteor pass is scheduled for the next 18 hours, or the orbits are old, the alerts check
(every 10 minutes) runs `schedule.sh` again by itself, at most once every 6 hours, and
says so in the log.

# Setting Gain

**Admin > Reception > Run the gain sweep** measures every gain step on each RTL-SDR and suggests the best one, with a
button that saves it ([gain](gain.md)). To set it by hand, use Admin > Settings: *Gain per receiver*, or the Meteors' own
gains. An RTL-SDR takes 0 to 49.6 dB; `rtl_test` lists its steps.

# Setting PPM

**Admin > Reception** measures the correction on every Meteor pass and says what to set. By hand:

PPM is the error rate measured in Parts Per Million of your RTL-SDR device. While most RTL-SDR have a low PPM, they no two devices have the same PPM. 
To evaluate what your device's PPM is you can do so at the command line as follows:

``` 

$ rtl_test -p
Found 1 device(s):
  0:  Realtek, RTL2838UHIDIR, SN: 00000001

Using device 0: Generic RTL2832U OEM
Found Rafael Micro R820T tuner
Supported gain values (29): 0.0 0.9 1.4 2.7 3.7 7.7 8.7 12.5 14.4 15.7 16.6 19.7 20.7 22.9 25.4 28.0 29.7 32.8 33.8 36.4 37.2 38.6 40.2 42.1 43.4 43.9 44.5 48.0 49.6 
[R82XX] PLL not locked!
Sampling at 2048000 S/s.
Reporting PPM error measurement every 10 seconds...
Press ^C after a few minutes.
Reading samples in async mode...
Allocating 15 zero-copy buffers
lost at least 148 bytes
real sample rate: 2047936 current PPM: -31 cumulative PPM: -31
real sample rate: 2048004 current PPM: 2 cumulative PPM: -14
real sample rate: 2048024 current PPM: 12 cumulative PPM: -5
real sample rate: 2047967 current PPM: -16 cumulative PPM: -8
real sample rate: 2048007 current PPM: 4 cumulative PPM: -5
real sample rate: 2047987 current PPM: -6 cumulative PPM: -6
real sample rate: 2048084 current PPM: 41 cumulative PPM: 1
real sample rate: 2048055 current PPM: 27 cumulative PPM: 4
real sample rate: 2047981 current PPM: -9 cumulative PPM: 3
real sample rate: 2048009 current PPM: 4 cumulative PPM: 3
real sample rate: 2047975 current PPM: -12 cumulative PPM: 2
real sample rate: 2047887 current PPM: -55 cumulative PPM: -3
real sample rate: 2048116 current PPM: 57 cumulative PPM: 2
real sample rate: 2048020 current PPM: 10 cumulative PPM: 2
real sample rate: 2048027 current PPM: 14 cumulative PPM: 3 
...
```

As you can see from my example above the PPM for my card is beginning to average at around 2/3. 
The longer I leave the test running the more accurate that average will become. 
These PPM figures can be used in the settings.yml to offset the frequency accuracy. 
Generally they don't make a lot of difference unless you have a card which is wildly offset from '0'.


# Images and Audio

Images are stored in `/srv/satwx/images`, one folder per category, satellite and day
(`meteor/<SAT>/<date>/`, `geo/<SAT>/<date>/`, thumbnails the same under `thumb/`), and recordings in
`/srv/satwx/audio` ([folders](folders.md)). nginx serves them to the web panel.

A capture whose page says "no images" although its images show is put right by the next `./install_and_upgrade.sh`. To redraw the images of the
passes whose recordings are still kept, run `./scripts/reprocess_meteor.sh`; to redo everything
the station still has data for, `./scripts/reprocess_all.sh`.

Meteor passes have no audio: SatDump decodes them live and the station keeps the decoded frames (`.cadu`) of the newest
`keep_recordings` passes. To try a weak pass again with its interference taken out, the station needs its
[raw recording](raw_recordings.md).

# White, yellow or Black Images

Channels 1 to 3 need sunlight. At night the images made from them come out white, yellow or black, so the station deletes
them (`drop_dark_images`, on by default) and shows the infrared ones. If you turned that setting off, such images on a
night pass are normal. When a satellite sends only daylight channels, a night pass gives no pictures at all, and the
Passes page says so ([Meteor](meteor.md#channels-and-the-images-they-give)).

# Images Not Showing for Captures

The capture's page starts with the most likely reason ([above](#why-a-pass-went-wrong)), and the Passes page shows one under
each pass that gave nothing. If a high pass gives nothing, check in this order:

1. **The receiver:** Admin > Reception's self-test, and `python3 scripts/tools/rtlsdr_list.py` for the serial in the settings.
2. **The bias tee**, if an LNA at the antenna gets its power through the cable: *Bias tee* in Admin > Settings, *Meteor
   satellites*.
3. **The antenna and its cable:** the pass's spectrogram shows whether any signal arrived.
4. **The log** (`/log`, or `/var/log/raspberry-satwx/output.log`) around the pass's time.

# Logs and settings files

Below are some useful commands in a more summary fashion:

* Edit the main configuration file: `nano $HOME/raspberry-satwx/config/settings.yml`
* View the generated configuration (do not edit this one): `less ~/.raspberry-satwx.conf`
* Read the main log file: `less /var/log/raspberry-satwx/output.log`
* List the scheduled passes: `atq`
* Cancel a pass: `atrm <job_id>`
* Location of the tmp directory: `~/raspberry-satwx/tmp/`
* Location of the recordings: Meteor (decoded frames, `.cadu`) in `/srv/satwx/audio/meteor`
* Location of the database: `~/raspberry-satwx/db/panel.db`
* Location of the images: `/srv/satwx/images` (by category, satellite and day; see [folders](folders.md))

# Webpanel Expired Certificate

With *HTTPS done for you* (`tls_auto`) the station renews its certificate by itself, daily at 03:41 when under 30 days are
left. `sudo sw1-tls status` shows the end date and `sudo sw1-tls renew` tries again now; the reason for a failure is in the
Live log, on the line `HTTPS certificate:`. A certificate you made yourself (`enable_tls`) is yours to renew. See
[HTTPS](tls_webserver.md).

# nginx Debugging Shortcuts

* Access log: `/var/log/nginx/access.log`
* Error log: `/var/log/nginx/error.log`
* FPM log: `/var/log/php8.2-fpm.log` (8.4 on Trixie, here and below)
* Check for PHP-FPM: `sudo ps aux | grep 'php'`
* Check if the FPM service is installed: `sudo systemctl list-unit-files | grep -E 'php[^fpm]*fpm'`
* Check if the FPM service is running: `sudo systemctl is-active php8.2-fpm.service`
* Restart FPM service: `sudo systemctl restart php8.2-fpm.service`
* Detailed check on the service: `systemctl status nginx`
* Start service: `systemctl start nginx`
* Check syntax `sudo nginx -t`
* Restart service: `systemctl restart nginx`
* Filter error logs: `tail -f /var/log/nginx/error.log`
* Check if nginx is binding to the ports: `netstat -plant | grep '80\|443'`
