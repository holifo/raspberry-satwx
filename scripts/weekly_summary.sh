#!/bin/bash
#
# The week's Meteor passes to Discord (discord_weekly, v1.6.0): run by cron on Monday mornings.
# Does nothing without a discord_webhook or with discord_weekly off.
#
#   weekly_summary.sh            post the summary
#   weekly_summary.sh --print    show it here instead of posting it

. "$HOME/.raspberry-satwx.conf"
. "$SATWX_HOME/scripts/common.sh"

out=$(python3 "$SATWX_HOME/scripts/tools/weekly_summary.py" "$DB_FILE" "$IMAGE_OUTPUT" 7 \
      "${DISCORD_SITE_URL:-}" "${STATION_TITLE:-}") || { log "Weekly summary failed" "WARN"; exit 1; }
picture=$(tail -n 1 <<< "$out")
if [ -f "$picture" ]; then message=$(head -n -1 <<< "$out"); else message=$out; picture=""; fi

if [ "$1" == "--print" ]; then
  echo "$message"
  [ -n "$picture" ] && echo "(picture: $picture)"
  exit 0
fi
[ "${DISCORD_WEEKLY:-false}" == "true" ] && [ -n "${DISCORD_WEBHOOK}" ] || exit 0
log "Posting the weekly summary to Discord" "INFO"
"$SATWX_HOME/scripts/push_discord.sh" "$message" ${picture:+"$picture"}
