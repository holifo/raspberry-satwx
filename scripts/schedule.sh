#!/bin/bash
#
# Purpose: High-level scheduling script - schedules all desired satellite
#          and orbital captures.
#
# Parameters:
#   -t: Update/re-download TLE files
#   -x: Wipe all existing future scheduled captures and start fresh
#
# Example:
#   ./schedule.sh -t -x
#
#
# Changes: 
#
# 09-Jul-2024 - AI4Y 
#    Unsetting XTERM varibles during scheduling passes, so that AT jobs are not running as XTERM envionmment which causes image annotations 
#    to fail due to : # (wkhtmltoimage:106508): Gtk-WARNING **: 19:48:38.546: cannot open display:

# import common lib and settings
. "$HOME/.raspberry-satwx.conf"
. "$SATWX_HOME/scripts/common.sh"

unset `env | egrep "WAYLAND|WAYFIRE|SESSION|TERM|GIO_|DISPLAY|GPG|QT_|SAL|XDG_" | egrep -o '^[^=]+'`
export XDG_RUNTIME_DIR=/tmp/runtime-${USER};mkdir -p -m 700 $XDG_RUNTIME_DIR

# TLE data files
WEATHER_TXT="${SATWX_HOME}/tmp/weather.txt"
TLE_OUTPUT="${SATWX_HOME}/tmp/orbit.tle"

# check if TLE file should be updated
update_tle=0
wipe_existing=0
while getopts ":tx" opt; do
  case $opt in
    # update TLE files
    t)
      update_tle=1
      ;;
    x)
      wipe_existing=1
      ;;
    *)
      echo "Usage: schedule.sh [-t] [-x]  (-t: download the orbits now, -x: wipe and schedule again)" >&2
      exit 1
      ;;
  esac
done

# a computer without a clock battery starts at the time it was switched off: wait for the right time
wait_for_clock

# download the orbits anyway (as with -t) when there are none yet, when they are broken, or when
# they are over a day old: a first install whose download failed, or a Pi that was off at 00:01,
# would otherwise wait for the nightly run with nothing scheduled (public issue #2)
if [ "$update_tle" = 0 ]; then
  if ! tle_file_ok "$WEATHER_TXT" || ! grep -q '^1 57166' "$TLE_OUTPUT" 2>/dev/null ||
     ! grep -q '^1 59051' "$TLE_OUTPUT" 2>/dev/null; then
    log "No valid orbit data (TLEs) yet - downloading them now" "INFO"
    update_tle=1
  elif [ -n "$(find "$WEATHER_TXT" -mmin +1560 2>/dev/null)" ]; then
    log "Orbit data (TLEs) over a day old - downloading new ones" "INFO"
    update_tle=1
  fi
fi

if [ "${update_tle}" == "1" ]; then
  # wait (at most a minute, e.g. just after a boot) until a TLE source's name resolves. This only
  # checks DNS: ping is blocked on many networks and CelesTrak is unreachable from some, which
  # used to cost a minute of "waiting for DNS" lines before every update.
  waited=0
  until getent hosts celestrak.org >/dev/null || getent hosts tle.ivanstanojevic.me >/dev/null ||
        getent hosts www.amsat.org >/dev/null || getent hosts db.satnogs.org >/dev/null; do
    if [ $waited -ge 60 ]; then
      log "No DNS for any TLE source after ${waited} s - trying the downloads anyway" "WARN"
      break
    fi
    [ $waited -eq 0 ] && log "Waiting for DNS before downloading TLEs (up to 60 s)..." "INFO"
    sleep 5; ((waited+=5))
  done
  [ $waited -gt 0 ] && [ $waited -lt 60 ] && log "DNS ready after ${waited} s" "INFO"

  # get the txt files for orbit information. CelesTrak sometimes fails (HTTP 500): the old
  # files are only replaced by a download that holds both Meteors' TLEs, because an empty
  # file leaves SatDump with no orbits (no map overlay, projections or MCIR) and nothing
  # to schedule passes from.
  log "Downloading new TLE files from source" "INFO"
  tle_tmp=$(mktemp)
  got_tle=0
  # CelesTrak: two tries over https (it sometimes answers HTTP 500 for a moment), one over http;
  # then the backups in the owner's order: TLE API, AMSAT, SatNOGS DB (backup_tle.py).
  # -t 1: wget's own retries would multiply the wait when a site is unreachable.
  for url in "https://celestrak.org/NORAD/elements/gp.php?GROUP=weather&FORMAT=tle" \
             "https://celestrak.org/NORAD/elements/gp.php?GROUP=weather&FORMAT=tle" \
             "http://celestrak.org/NORAD/elements/gp.php?GROUP=weather&FORMAT=tle"; do
    if wget -q -t 1 -T 20 "$url" -O "$tle_tmp" >> $SATWX_LOG 2>&1 && tle_file_ok "$tle_tmp"; then
      got_tle=1; break
    fi
    log "TLE download from CelesTrak failed: $url" "WARN"
    sleep 5
  done
  # backups when CelesTrak can't be reached: TLE API, then AMSAT, then the SatNOGS DB
  if [ "$got_tle" = 0 ]; then
    # with HRPT on, its satellites too; one of them missing at a source doesn't stop the Meteors'
    hrpt_norads=()
    [ -n "${HRPT_SATS:-}" ] && mapfile -t hrpt_norads < <(python3 "$SATWX_HOME/scripts/tools/hrpt.py" norads "$HRPT_SATS" | grep -v METEOR)
    partial=""   # the first source with both Meteors but not every HRPT satellite: used if none has them all
    for src in tleapi amsat satnogs; do
      if python3 "$SATWX_HOME/scripts/tools/backup_tle.py" $src "$tle_tmp" 57166="METEOR-M2 3" 59051="METEOR-M2 4" "${hrpt_norads[@]}" >> $SATWX_LOG 2>&1 && tle_file_ok "$tle_tmp"; then
        got_tle=1
        log "CelesTrak failed - TLEs from $(tle_source_name $src) instead" "WARN"
        break
      fi
      if [ -z "$partial" ] && [ ${#hrpt_norads[@]} -gt 0 ] && tle_file_ok "$tle_tmp"; then
        partial=$src; cp "$tle_tmp" "$tle_tmp.partial"
      fi
      : > "$tle_tmp"   # so the next source's answer isn't mistaken for this one's
      log "TLE backup $(tle_source_name $src) failed" "WARN"
    done
    if [ "$got_tle" = 0 ] && [ -n "$partial" ]; then
      mv "$tle_tmp.partial" "$tle_tmp"; got_tle=1
      log "CelesTrak failed - TLEs from $(tle_source_name $partial) instead, without some HRPT satellites" "WARN"
    fi
    rm -f "$tle_tmp.partial"
  fi

  if [ "$got_tle" = 1 ]; then
    mv "$tle_tmp" "${WEATHER_TXT}"
    log "Copying TLEs for SatDump" "INFO"
    cp "${WEATHER_TXT}" "/home/$TARGET_USER/.config/satdump/satdump_tles.txt" >> $SATWX_LOG 2>&1

    # create tle files for scheduling
    #   note: it's really unfortunate but a directory structure any deeper than 'tmp' in the
    #   below results in a buffer overflow reported by the predict application, presumably
    #   because it cannot handle that level of sub-directory
    log "Clearing and re-creating TLE file with latest..." "INFO"
    { grep "METEOR-M2 3" "$WEATHER_TXT" -A 2; grep "METEOR-M2 4" "$WEATHER_TXT" -A 2; } > "${TLE_OUTPUT}.new" &&
      mv "${TLE_OUTPUT}.new" "$TLE_OUTPUT"
  else
    rm -f "$tle_tmp"
    if tle_file_ok "$WEATHER_TXT"; then
      log "No TLE source sent valid TLEs - keeping the previous ones ($(date -r "$WEATHER_TXT" '+%d-%m-%Y %H:%M'))" "WARN"
      # put them back for SatDump too, in case its own copy was emptied
      tle_file_ok "/home/$TARGET_USER/.config/satdump/satdump_tles.txt" ||
        cp "${WEATHER_TXT}" "/home/$TARGET_USER/.config/satdump/satdump_tles.txt"
    else
      log "No TLE source sent valid TLEs and there are no previous ones - nothing scheduled" "ERROR"
      exit 1
    fi
  fi
else
  log "Not updating local copies of TLE files from source" "INFO"
fi

# publish the TLEs for the web panel's ground-track map (Satellites tab)
if [ -f "${TLE_OUTPUT}" ] && [ -d "${WEB_HOME}/App/Static" ]; then
  cp "${TLE_OUTPUT}" "${WEB_HOME}/App/Static/meteor.tle" 2>> $SATWX_LOG ||
    log "Could not copy TLE file for the web panel map" "WARN"
fi
# the RTL-SDRs and what each records, for the web panel's Live log (sdr_roles, common.sh). Written before the "all passes already scheduled" exit
# below, so a re-install or a dongle swap updates them too.
sdr_roles > "${STATUS_DIR}/sdr.json.tmp" 2>/dev/null && mv "${STATUS_DIR}/sdr.json.tmp" "${STATUS_DIR}/sdr.json"
# this project's dongles for Raspberry-Downlink on the same Pi (shared_claims, common.sh)
shared_claims
note_site Raspberry-SatWX

# section to remove all existing scheduled jobs/captures and clear
# all future database captures, making room for a brand new schedule
# What is scheduled depends on these settings: when they changed since the last run (an update
# that added satellites, the switch, the gains), schedule everything again. Without this
# a station whose days were already scheduled kept the old list until those days had passed.
SCHED_SIG_FILE="${SATWX_HOME}/tmp/schedule.sig"
sched_sig="satwx1|${SDR_GAINS:-}|${METEOR_M2_3_SCHEDULE}|${METEOR_M2_4_SCHEDULE}|${DAYS_TO_SCHEDULE_PASSES}|rot:${ROTATOR_ENABLE:-false}:${ROTATOR_LEAD:-60}:${ROTATOR_SATS:-}|${SATWX_HOME}"
[ -n "${HRPT_SATS:-}" ] && sched_sig="$sched_sig|hrpt:${HRPT_SATS}:${HRPT_RECEIVER}:${HRPT_MIN_ELEV}:${HRPT_START_ELEV}:${HRPT_GAIN}"
if [ "${wipe_existing}" != "1" ] && [ "$(cat "$SCHED_SIG_FILE" 2>/dev/null)" != "$sched_sig" ]; then
  log "The satellites to record changed since the last schedule - scheduling every pass again" "INFO"
  wipe_existing=1
fi

atq_date=""
if [ "${wipe_existing}" == "1" ]; then
  # remove 'at' jobs to make way for new jobs
  # only this project's jobs: Raspberry-Downlink on the same Pi has its own (own_jobs, common.sh)
  log "Clearing existing scheduled 'at' capture jobs..." "INFO"
  for i in $(own_jobs); do
    atrm "$i"
  done

  # remove database passes for remainder of day
  cur_ms=$(date +"%s")
  log "Clearing existing passes specified in the database for remainder of the captures..." "INFO"
  $SQLITE3 $DB_FILE "DELETE FROM predict_passes WHERE pass_start > $cur_ms;"
else
  log "Determining latest scheduled capture job date..." "INFO"
  atq_date=$(own_jobs --lines | sort -k 6n -k 3M -k 4n -k 5 -k 7 -k 1 | awk '{print $3 " " $4 ", " $6}' | tail -1)
fi

start_time_ms=$(date +"%s")
last_day=$(($DAYS_TO_SCHEDULE_PASSES - 1))
end_time_ms=$(date --date="+${last_day} days 23:59:59" +"%s")
if [ -z "${atq_date}" ]; then
  log "No passes currently scheduled - scheduling all passes starting now through ${end_time_ms} ms..." "INFO"
else
  # calculate current day of last passes and what should be the
  # latest day of scheduled passes - assume if we've scheduled into
  # any point of the last day, we're covering all passes already
  latest_scheduled_ms=$(date --date="${atq_date} 23:59:59" +"%s")
  future_schedule_ms=$(date --date="+${last_day} days 00:00:00" +"%s")

  if [ "${latest_scheduled_ms}" -ge "${future_schedule_ms}" ]; then
    log "All passes already scheduled to latest date - nothing to be done" "INFO"
    exit
  else
    start_time_ms=$(($latest_scheduled_ms + 60))
    log "Scheduling starting at ${start_time_ms} ms through ${end_time_ms} ms..." "INFO"
  fi
fi

# for each pass's plan (pass_plan.py, called by schedule_captures.sh): the RTL-SDR it records on
read -r meteor_idx m_mode <<< "$(meteor_sdr_index)"
export PLAN_SDR="${meteor_idx:--}"

# create schedules to call respective receive scripts
log "Scheduling new capture jobs..." "INFO"
if [ "$METEOR_M2_3_SCHEDULE" == "true" ]; then
  log "Scheduling Meteor-M2 3 captures..." "INFO"
  $SATWX_HOME/scripts/schedule_captures.sh "METEOR-M2 3" "receive_meteor.sh" $TLE_OUTPUT $start_time_ms $end_time_ms >> $SATWX_LOG 2>&1
fi
if [ "$METEOR_M2_4_SCHEDULE" == "true" ]; then
  log "Scheduling Meteor-M2 4 captures..." "INFO"
  $SATWX_HOME/scripts/schedule_captures.sh "METEOR-M2 4" "receive_meteor.sh" $TLE_OUTPUT $start_time_ms $end_time_ms >> $SATWX_LOG 2>&1
fi
# the HRPT passes for the tracking dish (hrpt_sats, docs/hrpt.md)
[ -n "${HRPT_SATS:-}" ] && "$SATWX_HOME/scripts/schedule_hrpt.sh" "$start_time_ms" "$end_time_ms" >> $SATWX_LOG 2>&1
log "Done scheduling jobs!" "INFO"
echo "$sched_sig" > "$SCHED_SIG_FILE" 2>/dev/null

# Check if the variable is set and true
if [ "$SELECT_BEST_OVERLAPPING_PASSES" == true ]; then
    log "Program automatically selected the best pass!" "INFO"
    $SATWX_HOME/scripts/select_best_overlapping_passes.py $DB_FILE
else
    log "You should manually remove overlapping passes." "INFO"
fi

# the Meteor passes now scheduled, for Raspberry-Downlink on the same Pi (it borrows this dongle
# only between them)
shared_passes
