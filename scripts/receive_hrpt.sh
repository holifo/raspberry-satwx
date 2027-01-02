#!/bin/bash
#
# Records and decodes one HRPT pass with the tracking dish (hrpt_sats, docs/hrpt.md).
#
#   receive_hrpt.sh NAME BASE START END MAX_ELEV DIRECTION SIDE
#   receive_hrpt.sh "METOP-B" METOP-B-20270102-160355 1798912635 1798913377 46 Northbound E
#
# `satdump live` writes the frames (.cadu) during the pass and lets go of the receiver at its end;
# the pictures are made from the frames afterwards. The dish has a receiver of its own, so this runs
# beside a Meteor's 137 MHz pass (its own folder, port 8093 and live/hrpt.json).
# Testing without a dish: HRPT_TEST_FILE=<cf32 samples> plays a file instead of the receiver.

. "$HOME/.raspberry-satwx.conf"
. "$SATWX_HOME/scripts/common.sh"

export SAT_NAME=$1 SAT_MAX_ELEVATION=$5 PASS_DIRECTION=$6 PASS_SIDE=$7
BASE=$2; EPOCH_START=$3; EPOCH_END=$4
export START_DATE; START_DATE=$(date -d "@$EPOCH_START" '+%d-%m-%Y %H:%M')
TOOL="$SCRIPTS_DIR/tools/hrpt.py"
PORT=8093
STATUS="$STATUS_DIR/hrpt.json"
PASS_REL=$(pass_rel "$BASE")
IMAGE_FILE_BASE="$IMAGE_OUTPUT/$PASS_REL"
IMAGE_THUMB_BASE="$IMAGE_OUTPUT/thumb/$PASS_REL"

failed() {          # REASON TEXT: no pass recorded: why, on the Passes page and in the log
  log "HRPT: $SAT_NAME not recorded: $2" "WARN"
  $SQLITE3 "$DB_FILE" "UPDATE predict_passes SET fail_reason = '$1' WHERE pass_start = $EPOCH_START;" >> "$SATWX_LOG" 2>&1
  exit 1
}

# one HRPT recording at a time (the frames of the one before may still be decoding)
exec 9> "$SATWX_HOME/tmp/hrpt.lock"

read -r ok pipeline mhz rate source < <(python3 "$TOOL" plan "$SAT_NAME" "${HRPT_RECEIVER:-airspy_mini}")
[ -n "$source" ] || failed hrpt_rx "unknown satellite"
[ "$ok" == "ok" ] || failed hrpt_rx "it needs at least $(awk -v r="$rate" 'BEGIN { printf "%.1f", r / 1e6 }') MS/s, more than ${HRPT_RECEIVER} gives"

# the receiver: the dish's own, in each kind's SatDump options
read -r sdr_state sdr_id < <(hrpt_sdr)
case "$sdr_state" in
  none)  [ -n "${HRPT_TEST_FILE:-}" ] || failed hrpt_rx "no free receiver for the dish${HRPT_SDR_DEVICE:+ (hrpt_sdr_device '$HRPT_SDR_DEVICE')}" ;;
  taken) failed hrpt_rx "its receiver is also the Meteors', the other dish's or Raspberry-Downlink's: the dish needs its own (hrpt_sdr_device)" ;;
esac
id_args=()
[ -n "$sdr_id" ] && [ "$sdr_id" != "-" ] && id_args=(--source_id "$sdr_id")
gain=${HRPT_GAIN:-18}
case "$source" in
  rtlsdr)  gain_args=(--gain "$gain") ;;
  airspy)  gain_args=(--general_gain "$(awk -v g="$gain" 'BEGIN { g = int(g + 0.5); print g > 21 ? 21 : g }')") ;;
  hackrf)  read -r lna vga < <(awk -v g="$gain" 'BEGIN { l = int(g / 8) * 8; if (l > 40) l = 40; v = int((g - l) / 2) * 2; if (v > 62) v = 62; print l, v }')
           gain_args=(--lna_gain "$lna" --vga_gain "$vga") ;;
  sdrplay) gain_args=(--if_gain "$(awk -v g="$gain" 'BEGIN { g = int(g + 0.5); if (g < 20) g = 20; if (g > 59) g = 59; print g }')" --lna_gain 5)
           sdrplay_check ;;
  mirisdr) gain_args=(--gain "$(awk -v g="$gain" 'BEGIN { g = int(g / 10 + 0.5); print g > 10 ? 10 : g }')") ;;
esac
bias=()
[ "${HRPT_BIAS_TEE:-false}" == "true" ] && bias=(--bias)
src_args=(--source "$source" "${id_args[@]}" "${gain_args[@]}" "${bias[@]}")
[ -n "${HRPT_TEST_FILE:-}" ] && src_args=(--source file --file_path "$HRPT_TEST_FILE")
export GAIN=$gain
export DISH_LINE="$mhz MHz HRPT dish"          # instead of the 137 MHz antenna in the pictures' label

# `at` starts on the minute: wait for the second the satellite is up
while [ "$(date +%s)" -lt "$EPOCH_START" ]; do sleep 1; done

# the rotator's tracker decided LEAD s ago whether this pass gets it (live/rotator.json)
if [ "${ROTATOR_ENABLE:-false}" == "true" ] && [ "$("$SATWX_HOME/scripts/rotator.sh" uses "$SAT_NAME")" != "no" ]; then
  rot=$(python3 -c '
import json, sys
d = json.load(open(sys.argv[1]))
print(d.get("state") if abs(d.get("start", 0) - int(sys.argv[2])) < 5 else "other")' "$STATUS_DIR/rotator.json" "$EPOCH_START" 2>/dev/null)
  case "$rot" in
    clash) failed rotator "the rotator follows another, higher pass" ;;
    waiting|pointing|tracking) : ;;
    *) log "HRPT: the rotator is not following $SAT_NAME (${rot:-no state}): recording anyway" "WARN" ;;
  esac
fi
flock -w 60 9 || failed hrpt_rx "the recording before it still has the receiver"

seconds=$((EPOCH_END - $(date +%s)))
[ "$seconds" -ge 30 ] || { log "HRPT: $SAT_NAME is over already" "WARN"; exit 0; }
pass_dirs "$PASS_REL"
# the pictures of a long pass take about 2 GB while they are made: on the disk unless the RAM disk is that big
WORK_DIR=$(WORK_RAM_MB=3000 work_dir "hrpt-$BASE")
cd "$WORK_DIR" || { log "HRPT: can't use the working folder $WORK_DIR" "ERROR"; exit 1; }
watch_pid=""; sd_pid=""
trap 'cd "$SATWX_HOME"; [ -n "$watch_pid" ] && kill "$watch_pid" 2>/dev/null; [ -n "$sd_pid" ] && kill "$sd_pid" 2>/dev/null; rm -rf "$WORK_DIR"; rm -f "$STATUS"; recording_done' EXIT
trap 'exit 1' TERM INT

log "HRPT: recording $SAT_NAME at $mhz MHz for $seconds s ($source at $((rate / 1000)) kS/s, gain $gain${bias:+, bias tee}; max ${SAT_MAX_ELEVATION}°)" "INFO"
python3 "$TOOL" watch "$PORT" "$STATUS" "$WORK_DIR/stats.json" "$EPOCH_END" "sat=$SAT_NAME" "mhz=$mhz" \
  "start=$EPOCH_START" "max_elev=$SAT_MAX_ELEVATION" 9>&- 2>> "$SATWX_LOG" &
watch_pid=$!
recording_note "$SAT_NAME" "$EPOCH_START" "$EPOCH_END" "$SAT_MAX_ELEVATION" \
  "$([ "$source" == "rtlsdr" ] && [ "$sdr_id" != "-" ] && echo "$sdr_id")" "/passes#live"     # the "recording" links
started=$(date +%s)
$SATDUMP live "$pipeline" "$WORK_DIR" "${src_args[@]}" --samplerate "$rate" --frequency "${mhz}e6" \
  --timeout "$seconds" --http_server "127.0.0.1:$PORT" > "$WORK_DIR/satdump.log" 2>&1 9>&- &
sd_pid=$!
wait "$sd_pid"; sd_pid=""
ran=$(($(date +%s) - started))
kill "$watch_pid" 2>/dev/null; wait "$watch_pid" 2>/dev/null; watch_pid=""
rm -f "$STATUS"
recording_done
flock -u 9                             # the receiver is free for the next pass

CADU="$WORK_DIR/$pipeline.cadu"
cadu_bytes=$(stat -c %s "$CADU" 2>/dev/null || echo 0)
read -r snr_peak snr_avg locked < <(python3 -c '
import json, sys
d = json.load(open(sys.argv[1]))
v = lambda k: "NULL" if d.get(k) is None else d[k]
print(v("snr_peak"), v("snr_avg"), v("locked_s"))' "$WORK_DIR/stats.json" 2>/dev/null || echo "NULL NULL NULL")
quality=NULL
[ "$locked" != NULL ] && quality=$(( locked * 100 / seconds )) && [ "$quality" -gt 100 ] && quality=100
log "HRPT: $SAT_NAME: $((cadu_bytes / 1048576)) MB of frames, decoder locked ${locked} s of $seconds, peak SNR ${snr_peak} dB" "INFO"
if [ "$ran" -lt $((seconds / 2)) ]; then
  log "HRPT: SatDump stopped after $ran s: $(grep -aE '\(E\)|rror|ould not' "$WORK_DIR/satdump.log" | tail -n 1 | sed 's/\x1b\[[0-9;]*m//g')" "WARN"
fi

# ---- the pictures ---------------------------------------------------------------------------------
SUN_ELEV=$(python3 "$SCRIPTS_DIR/tools/sun.py" $(((EPOCH_START + EPOCH_END) / 2))); export SUN_ELEV
daylight=0; [ "${SUN_ELEV:-0}" -gt "${METEOR_M2_3_SUN_MIN_ELEV:-0}" ] && daylight=1
flip=false
[ "$PASS_DIRECTION" == "Northbound" ] && [ "$FLIP_METEOR_IMG" == "true" ] && flip=true
images=0
if [ "$cadu_bytes" -gt 100000 ]; then
  mkdir -p "$WORK_DIR/out"
  # (SatDump 1.2.3 stops with an error when one of a MetOp's smaller instruments sent nothing; the
  #  imager's pictures are written first, so they are there)
  nice -n 10 $SATDUMP "$pipeline" cadu "$CADU" "$WORK_DIR/out" >> "$WORK_DIR/satdump.log" 2>&1
  times_ok=0; satdump_times_ok "$WORK_DIR/out" "$EPOCH_START" && times_ok=1
  [ "$times_ok" == 1 ] || log "HRPT: $SAT_NAME's own clock was wrong: the pictures have no borders and no map" "WARN"
  for inst in AVHRR MSU-MR; do
    [ -f "$WORK_DIR/out/$inst/product.cbor" ] || continue
    comp=$([ "$inst" == "AVHRR" ] && echo "MSA (channel 1)" || echo MSA)
    CAPITALS_COMP=$([ "$daylight" == 1 ] && echo "$comp" || echo MCIR) CAPITALS_RES=0.015 \
      capitals_map "$WORK_DIR/out/$inst" "$daylight" "$EPOCH_START" "$IMAGE_FILE_BASE" "$SAT_NAME"
    capitals="$WORK_DIR/out/$inst/msu_mr_Capitals_map_projected.png"
  done
  card=$(nice -n 10 python3 "$TOOL" pictures "$WORK_DIR/out" "$WORK_DIR/png" "$daylight" "$flip" "$times_ok" 2>> "$SATWX_LOG")
  [ -s "${capitals:-}" ] && mkdir -p "$WORK_DIR/png" && mv "$capitals" "$WORK_DIR/png/Capitals_map_projected.png"
  one() {
    local name; name=$(basename "$1" .png)
    "$IMAGE_PROC_DIR/meteor_normalize_annotate.sh" "$1" "$IMAGE_FILE_BASE-$name.jpg" "$METEOR_IMAGE_QUALITY" >> "$SATWX_LOG" 2>&1
    "$IMAGE_PROC_DIR/thumbnail.sh" 300 "$IMAGE_FILE_BASE-$name.jpg" "$IMAGE_THUMB_BASE-$name.jpg" >> "$SATWX_LOG" 2>&1
    rm -f "$1"
  }
  for f in "$WORK_DIR"/png/*.png; do
    [ -e "$f" ] || continue
    one "$f" &
    throttle
  done
  wait
  images=$(find "$(dirname "$IMAGE_FILE_BASE")" -maxdepth 1 -name "$BASE-*.jpg" | wc -l)
  [ -n "$card" ] && cp "$IMAGE_THUMB_BASE-$card.jpg" "$IMAGE_THUMB_BASE-website-thumbnail.jpg" 2>> "$SATWX_LOG"
fi

# the frames of the newest HRPT_KEEP_FRAMES passes stay, to decode again with SatDump
FRAMES="${METEOR_AUDIO_OUTPUT%/meteor}/hrpt"
if [ "${HRPT_KEEP_FRAMES:-0}" -gt 0 ] && [ "$cadu_bytes" -gt 100000 ]; then
  mkdir -p "$FRAMES" && mv "$CADU" "$FRAMES/$BASE.cadu"
fi
ls -1t "$FRAMES"/*.cadu 2>/dev/null | tail -n +$((${HRPT_KEEP_FRAMES:-0} + 1)) | while read -r old; do rm -f "$old"; done

# the sky track, also for a pass without pictures
az=0; dirn=0
if [ "${PRODUCE_POLAR_AZ_EL}" == "true" ]; then
  python3 "$IMAGE_PROC_DIR/polar_plot.py" "$SAT_NAME" "$SATWX_HOME/tmp/hrpt.tle" "$EPOCH_START" "$EPOCH_END" "$LAT" "$LON" \
    "${HRPT_START_ELEV:-5}" "$PASS_DIRECTION" "$IMAGE_FILE_BASE-polar-azel.jpg" azel >> "$SATWX_LOG" 2>&1 &&
    "$IMAGE_PROC_DIR/thumbnail.sh" 300 "$IMAGE_FILE_BASE-polar-azel.jpg" "$IMAGE_THUMB_BASE-polar-azel.jpg" && az=1
fi
if [ "${PRODUCE_POLAR_DIRECTION}" == "true" ]; then
  python3 "$IMAGE_PROC_DIR/polar_plot.py" "$SAT_NAME" "$SATWX_HOME/tmp/hrpt.tle" "$EPOCH_START" "$EPOCH_END" "$LAT" "$LON" \
    "${HRPT_START_ELEV:-5}" "$PASS_DIRECTION" "$IMAGE_FILE_BASE-polar-direction.png" direction >> "$SATWX_LOG" 2>&1 &&
    "$IMAGE_PROC_DIR/thumbnail.sh" 300 "$IMAGE_FILE_BASE-polar-direction.png" "$IMAGE_THUMB_BASE-polar-direction.png" && dirn=1
fi

decoded=1; why=NULL
if [ "$images" -eq 0 ]; then
  decoded=0
  why="'$(pass_fail_reason "$snr_peak" "$locked" "$ran" "$seconds")'"
  [ "$dirn" == 1 ] && cp "$IMAGE_THUMB_BASE-polar-direction.png" "$IMAGE_THUMB_BASE-website-thumbnail.jpg"
fi
# sat_type 3: HRPT (0 = a Meteor's LRPT, 2 = the geostationary dish)
$SQLITE3 "$DB_FILE" "INSERT OR REPLACE INTO decoded_passes (pass_start, file_path, daylight_pass, sat_type, img_count, decoded,
    has_spectrogram, has_polar_az_el, has_polar_direction, has_pristine, has_histogram, gain, quality, snr_peak, snr_avg, locked_s, sat_name)
  VALUES ($EPOCH_START, '$PASS_REL', $daylight, 3, $images, $decoded, 0, $az, $dirn, 0, 0, '$gain', $quality, $snr_peak, $snr_avg, $locked, '$SAT_NAME');
  UPDATE predict_passes SET is_active = 0, fail_reason = $why WHERE pass_start = $EPOCH_START;" >> "$SATWX_LOG" 2>&1
pass_id=$($SQLITE3 "$DB_FILE" "SELECT id FROM decoded_passes WHERE pass_start = $EPOCH_START;")
if [ "$decoded" == 1 ]; then
  log "HRPT: $SAT_NAME: $images pictures made" "INFO"
  discord_pass "$PASS_REL" "$daylight" "$SAT_NAME" "$EPOCH_START" "$SAT_MAX_ELEVATION" "$PASS_DIRECTION" "$seconds" "$pass_id"
else
  log "HRPT: $SAT_NAME gave no pictures (${why//\'/})" "WARN"
fi
