#!/bin/bash
#
# Decode a Meteor pass again from its raw recording (v1.17.0, keep_raw_recordings,
# docs/raw_recordings.md): with the steady interference lines taken out (raw_clean.py) and with other
# decoder settings than the live ones. The try with the most good frames wins; when it beats what the
# site has, its pictures replace the old ones (reprocess_meteor.sh).
#
#   scripts/redecode_meteor.sh                 the raw recordings there are
#   scripts/redecode_meteor.sh NAME            decode one again, e.g. METEOR-M2-4-20261230-121224
#   scripts/redecode_meteor.sh --web           the web panel's button: {"base": NAME} on stdin, runs
#                                              in the background, answers JSON

. "$HOME/.raspberry-satwx.conf"
. "$SATWX_HOME/scripts/common.sh" > /dev/null

STATE="$STATUS_DIR/redecode.json"
LOCK="$SATWX_HOME/tmp/redecode.lock"
state() {   # STATE [BEFORE AFTER]
  printf '{"base":"%s","state":"%s","before":%d,"after":%d,"time":%s}\n' "$base" "$1" "${2:-0}" "${3:-0}" "$(date +%s)" > "$STATE.tmp" &&
    chmod 644 "$STATE.tmp" && mv "$STATE.tmp" "$STATE"
}
valid() { [[ "$1" =~ ^METEOR-M2-[34]-[0-9]{8}-[0-9]{6}$ ]] && [ -s "$RAW_DIR/$1.cu8" ] && [ -s "$RAW_DIR/$1.json" ]; }
field() { python3 -c 'import json,sys; v=json.load(open(sys.argv[1])).get(sys.argv[2]); print("" if v is None else v)' "$RAW_DIR/$base.json" "$1"; }

if [ "${1:-}" = "--web" ]; then
  base=$(head -c 300 | python3 -c 'import json,sys; print(json.load(sys.stdin)["base"])' 2>/dev/null)
  valid "$base" || { echo '{"ok":false,"error":"gone"}'; exit 1; }
  (flock -n 9) 9>"$LOCK" || { echo '{"ok":false,"error":"busy"}'; exit 2; }
  pass_clear 900 || { echo '{"ok":false,"error":"pass"}'; exit 3; }
  state running
  setsid nohup "$0" "$base" >> "$SATWX_LOG" 2>&1 < /dev/null &
  echo '{"ok":true}'
  exit 0
fi
base=${1:-}
if [ -z "$base" ]; then
  raw_prune
  python3 -c '
import json, sys, time
d = json.load(open(sys.argv[1]))
for n, v in sorted(d.items(), key=lambda i: i[1].get("start") or 0, reverse=True):
    print("  %s  %s  quality %s %%  %s frames  %s MB" % (n, time.strftime("%d/%m %H:%M", time.localtime(v["start"])), v.get("quality"), v.get("frames"), v["mb"]))
print("%d raw recordings. Decode one again: scripts/redecode_meteor.sh NAME" % len(d))' "$STATUS_DIR/raw.json"
  exit
fi
valid "$base" || { echo "No raw recording called $base (run this without a name for the list)"; exit 1; }
exec 9>"$LOCK"
flock -n 9 || { echo "Another one is being decoded now"; exit 2; }

work=$(mktemp -d "$SATWX_HOME/tmp/redecode.XXXXXX")     # on the disk: the files are large
finished=false
trap '$finished || state failed; rm -rf "$work"' EXIT
trap 'exit 1' INT TERM
renice -n 15 $$ >/dev/null 2>&1                        # a live pass and the other projects come first
say() { echo "$*"; log "redecode: $*" "INFO" > /dev/null; }

rate=$(field rate); mode=$(field mode); before=$(field frames); before=${before:-0}
state running
say "$base: decoding the raw recording again (the live decoding had $before frames)"
read -r clean_rate lines < <(python3 "$SATWX_HOME/scripts/tools/raw_clean.py" "$RAW_DIR/$base.cu8" "$work/clean.cs16" "$rate" 2>>"$SATWX_LOG")
[ -s "$work/clean.cs16" ] && [ -n "$clean_rate" ] || { say "$base: the recording could not be read"; exit 1; }
say "Steady lines taken out (kHz from the middle): ${lines:-none}"

best=0; best_name=""
try() {     # NAME FILE RATE FORMAT [SatDump options]
  local name=$1 file=$2 r=$3 fmt=$4 n out="$work/$1"; shift 4
  while ! pass_clear 300; do sleep 30; done               # a pass comes first
  timeout 1800 $SATDUMP "meteor_m2-x_lrpt$mode" baseband "$file" "$out" --samplerate "$r" --baseband_format "$fmt" "$@" >> "$SATWX_LOG" 2>&1 9>&-
  n=$(( $(stat -c %s "$out/meteor_m2-x_lrpt$mode.cadu" 2>/dev/null || echo 0) / 1024 ))
  say "  $name: $n frames"
  if [ "$n" -gt "$best" ]; then best=$n; best_name=$name; mv "$out/meteor_m2-x_lrpt$mode.cadu" "$work/best.cadu"; fi
  rm -rf "$out"
}
# SatDump's own loop (pll_bw 0.002) is slow to lock on a signal with a large Doppler shift
try "lines out, fast loop" "$work/clean.cs16" "$clean_rate" cs16 --pll_bw 0.006
try "lines out" "$work/clean.cs16" "$clean_rate" cs16
try "lines out, very fast loop" "$work/clean.cs16" "$clean_rate" cs16 --pll_bw 0.015
rm -f "$work/clean.cs16"
try "as recorded, fast loop" "$RAW_DIR/$base.cu8" "$rate" cu8 --pll_bw 0.006

# better means 2 % more frames, and enough of them for a picture (about 10 s)
if [ "$best" -lt 90 ] || [ "$best" -le $(( before * 102 / 100 )) ]; then
  finished=true; state same "$before" "$best"
  say "$base: nothing better than the live decoding ($before frames, now $best)"
  exit 0
fi
cadu="$METEOR_AUDIO_OUTPUT/$base.cadu"
[ "${KEEP_RECORDINGS:-0}" -gt 0 ] || cadu="$work/$base.cadu"
mv "$work/best.cadu" "$cadu.new" && mv "$cadu.new" "$cadu"
touch -d "@$(field start)" "$cadu"                     # its age decides when it is deleted
say "$base: $best frames with \"$best_name\", before $before: making its pictures"
# the process that decodes the frames must not keep this script's lock
if "$SATWX_HOME/scripts/reprocess_meteor.sh" -y "$cadu" >> "$SATWX_LOG" 2>&1 9>&- && on=$($SQLITE3 "$DB_FILE" \
     "SELECT img_count FROM decoded_passes WHERE file_path LIKE '%$base' ORDER BY id DESC LIMIT 1;") && [ "${on:-0}" -gt 0 ]; then
  python3 -c '
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d.setdefault("frames_live", d.get("frames")); d["frames"] = int(sys.argv[2])
json.dump(d, open(p, "w"))' "$RAW_DIR/$base.json" "$best"
  raw_prune
  finished=true; state better "$before" "$best"
  say "$base: done, its pictures are on the site"
else
  say "$base: no pictures could be made of it"
  exit 1
fi
