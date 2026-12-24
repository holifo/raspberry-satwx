#!/bin/bash
#
# Turn the Meteor captures on or off without running the whole install.
#
#   scripts/switch.sh meteor on|off   METEOR-M2 3 and M2 4 (both together)
#   scripts/switch.sh                 show what is on, and the connected RTL-SDRs
#   scripts/switch.sh --web …         from the web panel's switch (Admin > Passes): refused while
#                                     a pass is recording or within 2 minutes of the last change,
#                                     and the rescheduling runs in the background
#
# It saves the setting in config/settings.local.yml (so the next install keeps it), updates the
# installed copies (~/.raspberry-satwx.conf and the web panel's Config.php) and schedules again.
# A recording already running finishes.
#
# Exit codes: 0 done, 1 error, 2 a pass is recording, 3 changed too recently.

. "$HOME/.raspberry-satwx.conf"
. "$SATWX_HOME/scripts/common.sh"

web=0
if [ "${1:-}" == "--web" ]; then web=1; shift; fi

conf="$HOME/.raspberry-satwx.conf"
stamp="$SATWX_HOME/tmp/switch.stamp"
config_php="$WEB_HOME/Config/Config.php"

meteor_now=$([ "$METEOR_M2_3_SCHEDULE" == "true" ] || [ "$METEOR_M2_4_SCHEDULE" == "true" ] && echo true || echo false)
onoff() { [ "$1" == "true" ] && echo on || echo off; }

what="${1:-}"
state="${2:-}"
# the RTL-SDRs, and which one the Meteors record with
sdr_report() {
  local list idx other serial
  list=$(python3 "$SATWX_HOME/scripts/tools/rtlsdr_list.py")
  if [ -z "$list" ]; then
    echo "RTL-SDRs: none connected"
    return
  fi
  echo "RTL-SDRs (index, maker, model, serial):"
  echo "$list" | sed 's/^/  /'
  if [ "${RECEIVER_TYPE:-rtlsdr}" == "rtlsdr" ]; then
    if [ "$USE_DEVICE_STRING" == "true" ]; then
      serial=$(python3 "$SATWX_HOME/scripts/tools/rtlsdr_list.py" serial "${METEOR_M2_3_SDR_DEVICE_ID:-}")
      if [ -n "$serial" ]; then
        echo "Meteor: serial $serial (meteor_m2_x_sdr_device_id: ${METEOR_M2_3_SDR_DEVICE_ID})"
      else
        echo "Meteor: serial '${METEOR_M2_3_SDR_DEVICE_ID}' is NOT connected - passes will fail until it is, or until"
        echo "        meteor_m2_x_sdr_device_id names one of the serials above (Admin > Settings > Receiver)"
      fi
    else
      read -r idx _ <<< "$(meteor_sdr_index)"
      echo "Meteor: RTL-SDR #${idx} (the first one; use_device_string is off)"
    fi
  fi
  other=$(downlink_dongle)
  [ -n "$other" ] && echo "Raspberry-Downlink on this $(python3 "$SATWX_HOME/scripts/tools/machine.py") records with serial $other"
  echo "(choose the Meteors' one with use_device_string and meteor_m2_x_sdr_device_id: its serial)"
}

if [ -z "$what" ]; then
  echo "Meteor: $(onoff "$meteor_now")   (change with: $0 meteor on|off)"
  sdr_report
  exit 0
fi
if [ "$what" != "meteor" ] || [[ ! "$state" =~ ^(on|off)$ ]]; then
  echo "Usage: $0 [meteor on|off]"
  exit 1
fi

want=$([ "$state" == "on" ] && echo true || echo false)
if [ "$web" == "1" ]; then
  if pgrep -f "$METEOR_RUNNING" > /dev/null; then
    echo "A pass is being recorded - try again when it ends."
    exit 2
  fi
  if [ -f "$stamp" ] && [ $(( $(date +%s) - $(stat -c %Y "$stamp") )) -lt 120 ]; then
    echo "Changed a moment ago - try again in two minutes."
    exit 3
  fi
fi
if [ "$want" == "$meteor_now" ]; then
  echo "meteor is already $state."
  exit 0
fi

cd "$SATWX_HOME" || exit 1
touch "$stamp"

# save it (settings.local.yml + the merged copy), then the installed copies
python3 scripts/tools/settings.py set meteor_m2_3_schedule "$state" || exit 1
python3 scripts/tools/settings.py set meteor_m2_4_schedule "$state" || exit 1
python3 scripts/tools/settings.py merged config/.settings.merged.yml
for v in METEOR_M2_3_SCHEDULE METEOR_M2_4_SCHEDULE; do
  sed -i "s/^${v}=.*/${v}=${want}/" "$conf"
  grep -q "^${v}=" "$conf" || echo "${v}=${want}" >> "$conf"
done
[ -f "$config_php" ] && sed -i "s/const METEOR_ON = [a-z]*;/const METEOR_ON = ${want};/" "$config_php"
log "Meteor turned ${state}$([ "$web" == "1" ] && echo " from the web panel")" "INFO"

if [ "$want" == "false" ]; then
  # drop this project's Meteor jobs and future passes
  for j in $(own_jobs); do
    at -c "$j" 2>/dev/null | grep -q 'receive_meteor\.sh' && atrm "$j"
  done
  $SQLITE3 "$DB_FILE" "DELETE FROM predict_passes WHERE sat_name LIKE 'METEOR%' AND pass_start > $(date +%s);"
  shared_passes
  echo "Meteor is off."
  exit 0
fi

# on: schedule everything again from now
if [ "$web" == "1" ]; then
  # the web page shouldn't wait for the TLE download and predict
  nohup "$SATWX_HOME/scripts/schedule.sh" -t -x >> "$SATWX_LOG" 2>&1 < /dev/null &
  echo "meteor is on: its passes are being scheduled."
  exit 0
fi
echo "Scheduling the passes again..."
"$SATWX_HOME/scripts/schedule.sh" -t -x
n=$($SQLITE3 "$DB_FILE" "SELECT COUNT(*) FROM predict_passes WHERE sat_name LIKE 'METEOR%' AND is_active = 1 AND pass_start > $(date +%s);")
echo "Meteor is on: ${n:-0} passes scheduled."
