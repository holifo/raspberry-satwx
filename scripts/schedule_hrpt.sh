#!/bin/bash
#
# Schedules the HRPT passes (hrpt_sats, docs/hrpt.md): an `at` job for scripts/receive_hrpt.sh and, with
# rotator_enable, one for the rotator ROTATOR_LEAD s before. Called by schedule.sh.
#
#   schedule_hrpt.sh START END      (epoch seconds)
#
# A pass runs from where the satellite climbs over hrpt_start_elevation to where it sinks below it.
# One dish, one receiver: where two passes overlap the higher one is recorded, the other is shown
# on the Passes page as not scheduled.

. "$HOME/.raspberry-satwx.conf"
. "$SATWX_HOME/scripts/common.sh"

TLE="$SATWX_HOME/tmp/hrpt.tle"
mail_arg=""
[ "${DISABLE_AT_MAIL}" == "true" ] && mail_arg="-M"
at_when() { date --date="@$1" +"%H:%M %D"; }

python3 "$SCRIPTS_DIR/tools/hrpt.py" tle "$SATWX_HOME/tmp/weather.txt" "$TLE" "$HRPT_SATS" ||
  { log "HRPT: no orbits for $HRPT_SATS - nothing scheduled for the dish" "WARN"; exit 1; }

# the MetOps on the Satellites page's map too (schedule.sh just copied the Meteors' orbits there)
MAP_TLE="$WEB_HOME/App/Static/meteor.tle"
[ -w "$MAP_TLE" ] && ! grep -q '^METOP' "$MAP_TLE" && grep -A2 '^METOP' "$TLE" | grep -v '^--' >> "$MAP_TLE"

n=0
while IFS=$'\t' read -r name start end elev az az_top dir side use; do
  [ -n "$end" ] || continue
  # the pages join passes and captures on the start second: never one another pass has
  while [ -n "$($SQLITE3 "$DB_FILE" "SELECT 1 FROM predict_passes WHERE pass_start = $start;")" ]; do start=$((start + 1)); done
  job=0
  if [ "$use" == "1" ]; then
    base="${name// /-}-$(date -u -d "@$start" +%Y%m%d-%H%M%S)"
    printf -v cmd '%q ' "$SATWX_HOME/scripts/receive_hrpt.sh" "$name" "$base" "$start" "$end" "$elev" "$dir" "$side"
    job=$(echo "$cmd" | at "$(at_when "$start")" $mail_arg 2>&1 | sed -n 's/.*job \([0-9]\+\) at.*/\1/p')
    if [ -z "$job" ]; then log "HRPT: could not schedule $name at $start" "WARN"; continue; fi
    n=$((n + 1))
    if [ "${ROTATOR_ENABLE:-false}" == "true" ] && [ "$("$SATWX_HOME/scripts/rotator.sh" uses "$name")" != "no" ]; then
      printf -v cmd '%q ' "$SATWX_HOME/scripts/rotator.sh" track "$TLE" "$name" "$start" "$end"
      echo "$cmd" | at "$(at_when $((start - ${ROTATOR_LEAD:-60})))" $mail_arg > /dev/null 2>&1 ||
        log "HRPT: could not schedule the rotator for $name at $start" "WARN"
    fi
  fi
  plan=$(HRPT_RECEIVER="$HRPT_RECEIVER" HRPT_GAIN="$HRPT_GAIN" HRPT_BIAS_TEE="$HRPT_BIAS_TEE" \
         python3 "$SCRIPTS_DIR/tools/hrpt.py" planjson "$name")
  $SQLITE3 "$DB_FILE" "INSERT INTO predict_passes (sat_name, pass_start, pass_end, max_elev, is_active, pass_start_azimuth, azimuth_at_max, direction, at_job_id, plan)
    VALUES ('$name', $start, $end, $elev, $use, $az, $az_top, '$dir', $job, '$plan');" >> "$SATWX_LOG" 2>&1
done < <(python3 "$SCRIPTS_DIR/tools/hrpt.py" passes "$TLE" "$HRPT_SATS" "$1" "$2" \
           "${HRPT_MIN_ELEV:-25}" "${HRPT_START_ELEV:-5}" "$LAT" "$LON" "${ALT:-0}" 2>> "$SATWX_LOG")
log "HRPT: $n passes scheduled for the dish ($HRPT_SATS)" "INFO"
