#!/bin/bash
#
# The antenna rotator (scripts/tools/rotator.py; docs/rotator.md) with this station's settings.
#
#   rotator.sh track TLE SAT START END   follow one pass: the `at` job schedule_captures.sh adds
#                                         ROTATOR_LEAD s before each pass (rotator_enable)
#   rotator.sh uses SAT                   "yes" when this satellite's passes use the rotator, else "no"
#   rotator.sh --web status|stop|park|sun|plan
#   rotator.sh --web goto                 Admin > Rotator, as the station user (sudo rule
#                                         030_sw1-www-data); goto reads {"az": .., "el": ..} on stdin
#   rotator.sh status|stop|park|sun|plan|goto AZ EL   by hand, over SSH

# the station's settings (set -a: exported to rotator.py); without them, as in the web panel test on
# a dev machine, the environment's. No common.sh: nothing of it is needed here.
set -a
[ -f "$HOME/.raspberry-satwx.conf" ] && . "$HOME/.raspberry-satwx.conf"
set +a
SATWX_HOME="${SATWX_HOME:-$(cd "$(dirname "$0")/.." && pwd)}"
export STATUS_DIR="${IMAGE_OUTPUT:-/srv/satwx/images}/live" PROJECT=satwx
export LAT LON ALT DB_FILE
LOG="${SATWX_LOG:-/dev/null}"
TOOL="$SATWX_HOME/scripts/tools/rotator.py"

# HRPT (hrpt_sats, docs/hrpt.md): its dish has a narrow beam. Its passes are followed with the finer
# step and the lead of their own settings; with rotator_sats empty the rotator is the dish's alone;
# and a Meteor recorded in HRPT needs no second turn for its LRPT (the same satellite, the same time)
if [ -n "${HRPT_SATS:-}" ]; then
  hrpt=$(python3 "$SATWX_HOME/scripts/tools/hrpt.py" rotator-sats "$HRPT_SATS" "${ROTATOR_SATS:-}" 2>>"$LOG")
  [ -n "$hrpt" ] && export ROTATOR_SATS="$hrpt"
  case "${1#--web}:${3:-}" in
    track:*HRPT|track:METOP-*)
      export ROTATOR_TOLERANCE="${HRPT_AIM_STEP:-0.5}" ROTATOR_AHEAD="${HRPT_AIM_AHEAD:-0.5}" ;;
  esac
fi

[ "${1:-}" == "--web" ] && shift
case "${1:-}" in
  track)
    [ "$#" -eq 5 ] || { echo "usage: rotator.sh track TLE SAT START END" >&2; exit 2; }
    exec python3 "$TOOL" track "$2" "$3" "$4" "$5" 2>>"$LOG"
    ;;
  uses)
    [ "$#" -eq 2 ] || { echo "usage: rotator.sh uses SAT" >&2; exit 2; }
    exec python3 "$TOOL" uses "$2" 2>>"$LOG"
    ;;
  status|stop|park|sun|plan)
    exec python3 "$TOOL" "$1" 2>>"$LOG"
    ;;
  goto)
    if [ "$#" -ge 3 ]; then exec python3 "$TOOL" goto "$2" "$3" 2>>"$LOG"; fi
    exec python3 "$TOOL" goto - 2>>"$LOG"
    ;;
  *)
    echo "usage: rotator.sh track TLE SAT START END | uses SAT | status | stop | park | sun | plan | goto [AZ EL]" >&2
    exit 2
    ;;
esac
