#!/bin/bash
#
# Station alerts (v2.17.0, docs/discord.md "Alerts"; cron every 10 minutes): runs
# scripts/tools/alerts.py check and posts what changed to Discord when discord_alerts is on and
# there is a webhook. The problems also show on the Home tab ($STATUS_DIR/alerts.json), with or
# without Discord.
#
#   alerts.sh          check now
#   alerts.sh status   the problems now

set -a
. "$HOME/.raspberry-satwx.conf"
set +a
. "$SATWX_HOME/scripts/common.sh"

if [ "${1:-}" = status ]; then
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("\n".join(a["text"] for a in d["alerts"]) or "No problems")' "$STATUS_DIR/alerts.json" 2>/dev/null || echo "Not checked yet"
  exit 0
fi
msg=$(python3 "$SATWX_HOME/scripts/tools/alerts.py" check 2>>"$SATWX_LOG") || exit 1

# the watchdog (v1.6.0): no pass scheduled ahead, or orbits that stopped updating, start a fresh
# schedule (new orbits, every pass redone) in the background, at most every 6 hours
if grep -qE '"key": "(schedule|orbits)"' "$STATUS_DIR/alerts.json" 2>/dev/null; then
  stamp="$SATWX_HOME/tmp/watchdog.stamp"
  if [ ! -f "$stamp" ] || [ $(( $(date +%s) - $(stat -c %Y "$stamp") )) -ge 21600 ]; then
    touch "$stamp"
    log "Watchdog: no pass scheduled ahead or old orbits - rescheduling" "WARN" > /dev/null
    (flock -n "$SATWX_HOME/tmp/settings-schedule.lock" "$SATWX_HOME/scripts/schedule.sh" -t -x \
       >> "$SATWX_LOG" 2>&1 &)
  fi
fi
[ -n "$msg" ] || exit 0
while read -r line; do log "Alert: $line" "WARN" > /dev/null; done <<< "$msg"
if [ "${DISCORD_ALERTS:-false}" = "true" ] && [ -n "${DISCORD_WEBHOOK:-}" ]; then
  "$SATWX_HOME/scripts/push_discord.sh" "**${STATION_TITLE:-Raspberry-SatWX}**
$msg"
fi
exit 0
