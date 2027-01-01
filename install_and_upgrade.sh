#!/bin/bash
#
# Install or upgrade a Raspberry-SatWX Meteor station.
# Run from ~/raspberry-satwx as the normal user (not with sudo):
#   cd ~/raspberry-satwx && git pull && ./install_and_upgrade.sh
#
# Options:
#   -y, --yes        don't ask: wait for a running capture, reboot after a first install
#   --no-reboot      never reboot at the end (a first install then needs a manual reboot)
#   -h, --help       show this help
#
# Everything is also written to ~/raspberry-satwx/install.log.

REPO="$HOME/raspberry-satwx"
LOG="$REPO/install.log"
ASSUME_YES=false
NO_REBOOT=false

# ---- output helpers -------------------------------------------------------------
if [ -t 1 ]; then
  RED=$(tput setaf 1); GREEN=$(tput setaf 2); YELLOW=$(tput setaf 3); DIM=$(tput dim); BOLD=$(tput bold); RESET=$(tput sgr0)
fi
STEP=0
STEPS=7
START=$(date +%s)

LOGGING=false
die()  { >&2 echo "${RED}✗ Error: $1${RESET}"; $LOGGING && >&2 echo "  ${DIM}Full output: $LOG${RESET}"; exit 1; }
warn() { echo " ${YELLOW}! $1${RESET}"; }
step() { STEP=$((STEP + 1)); echo ""; echo "${BOLD}[$STEP/$STEPS] $1${RESET}"; }
ok()   { echo " ${GREEN}✓ $1${RESET}"; }
ask()  { $ASSUME_YES && return 0; local a; read -r -p " $1 [Y/n] " a < /dev/tty; [[ -z "$a" || "$a" =~ ^[Yy] ]]; }

usage() { sed -n '3,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0; }

while [ $# -gt 0 ]; do
  case "$1" in
    -y|--yes)    ASSUME_YES=true ;;
    --no-reboot) NO_REBOOT=true ;;
    -h|--help)   usage ;;
    *)           die "Unknown option: $1 (see --help)" ;;
  esac
  shift
done

# ---- checks before touching anything ---------------------------------------------
[ $EUID -eq 0 ] && die "Don't run this with sudo; run it as your normal user"

[ -d "$REPO/.git" ] || die "The repository must be cloned to ~/raspberry-satwx"
cd "$REPO" || die "Can't change to $REPO"
MACHINE=$(python3 scripts/tools/machine.py 2>/dev/null || echo PC)     # Pi, BRIX, …: what the texts call it

# only one install at a time
exec 9>"/tmp/sw1-install.lock"
if ! flock -n 9; then
  # the other install's processes (this run's own subshells close the lock first, so only $$ is ours)
  holder=$( { exec 9>&-; fuser /tmp/sw1-install.lock 2>/dev/null | tr -s " " "\n" | grep -vx "$$" | grep . | xargs -r ps -o pid=,etime=,args= -p 2>/dev/null; } )
  die "Another install is already running${holder:+:
$holder}"
fi

# everything from here on also goes to the log file
: > "$LOG"
exec > >(tee -a "$LOG") 2>&1
LOGGING=true

echo "${BOLD}Raspberry-SatWX - install/upgrade v$(cat VERSION 2>/dev/null || echo '?') ($(git rev-parse --short HEAD 2>/dev/null))${RESET}"
echo "${DIM}$(date '+%d/%m/%Y %H:%M:%S') · log: $LOG${RESET}"

step "Checking the system"

codename=$(. /etc/os-release && echo "${DEBIAN_CODENAME:-$VERSION_CODENAME}")  # Debian-based (LMDE "gigi" = trixie)
case "$codename" in
  bookworm|trixie) ;;
  *) die "This station needs Raspberry Pi OS / Debian Bookworm or Trixie (found: ${codename:-unknown})" ;;
esac
arch=$(dpkg --print-architecture)
case "$arch" in arm64|armhf|amd64) ;; *) die "Unsupported architecture: $arch" ;; esac
satdump_deb=$(ls software/satdump_*_"${codename}"_"${arch}".deb 2>/dev/null | head -1)
[ -n "$satdump_deb" ] || die "No SatDump package for ${codename} ${arch} in software/.
      Build it once on this ${MACHINE} with scripts/tools/build_satdump_deb.sh (about an hour), then run this again."
ok "OS: ${codename^} ($arch)"

free_mb=$(df -Pm / | awk 'NR==2 {print $4}')
[ "$free_mb" -lt 1024 ] && die "Only ${free_mb} MB free on / - free at least 1 GB first"
[ "$free_mb" -lt 3072 ] && warn "Only ${free_mb} MB free on / (3 GB or more is better for captures)"
ok "Disk: ${free_mb} MB free"

getent hosts deb.debian.org >/dev/null || die "No internet/DNS - apt and the orbit download need it"
ok "Internet: OK"

# sudo once now, so the steps below don't stop half-way for a password
. scripts/tools/sudo_password.sh
sudo_start || die "This script needs sudo rights"
# (9>&-: the loop must not hold the install lock after the install ends)
( while kill -0 $$ 2>/dev/null; do sudo -n true; sleep 50; done ) >/dev/null 2>&1 9>&- &

# local changes to tracked files block the next "git pull"
changed=$(git status --porcelain --untracked-files=no)
if [ -n "$changed" ]; then
  warn "These repo files were changed on this ${MACHINE} (the next 'git pull' may refuse to run):"
  echo "$changed" | sed 's/^/     /'
  warn "Undo with: git checkout -- <file>"
fi

# don't restart services or swap libraries in the middle of a pass: ours, or Raspberry-Downlink's on
# the same computer (the RTL-SDR driver is shared)
recording() { pgrep -f "satdump live|^(/usr)?/bin/bash [^ ]*/receive_(sat|meteor|hrpt)\.sh " >/dev/null; }
if recording; then
  warn "A pass is being recorded right now."
  if ask "Wait for it to finish before installing?"; then
    echo -n "   waiting"
    while recording; do echo -n "."; sleep 15; done
    echo " done"
  else
    die "Stopped - run the install again after the pass"
  fi
fi

# a first install reboots at the end; the station's shell settings (or, on stations from before
# v1.23.0 and raspberry-noaa-v2 ones, the RTL-SDR modprobe config) mark an existing install
install_type='install'
{ [ -f "$HOME/.raspberry-satwx.conf" ] || [ -f /etc/modprobe.d/rtlsdr.conf ]; } && install_type='upgrade'
ok "Mode: $install_type"

# Raspberry-Downlink on this Pi too (docs/two_projects.md): each keeps its own folder, settings,
# web panel (its own nginx site and port) and scheduled jobs; they share the RTL-SDRs
if [ -f "$HOME/.raspberry-downlink.conf" ]; then
  ok "Raspberry-Downlink is on this ${MACHINE} too: both run side by side"
fi

step "Station settings"
sudo apt-get install -qq -y python3-yaml python3-jsonschema >/dev/null \
  || die "Could not install the Python modules needed to check the settings"
# a Pi that ran Raspberry-Downlink v2.x: its weather settings come over once (docs/two_projects.md)
if imported=$(python3 scripts/tools/import_from_downlink.py settings "$REPO" 2>&1); then
  [ -n "$imported" ] && ok "From Raspberry-Downlink: $imported"
else
  warn "Could not bring the settings over from Raspberry-Downlink: $imported"
fi
# answers to the setup questions live in config/settings.local.yml (not in git), over settings.yml
if [ -f config/settings.local.yml ] || [ "$install_type" == "upgrade" ]; then
  # questions added since this station was set up (e.g. SD card or SSD) are asked once
  $ASSUME_YES || python3 scripts/tools/settings.py ask-new || die "Setup questions stopped"
  python3 scripts/tools/settings.py summary
  if $ASSUME_YES; then
    ok "Keeping these settings"
  elif ask "Keep these settings?"; then
    ok "Keeping these settings"
  else
    python3 scripts/tools/settings.py setup || die "Setup questions stopped"
  fi
elif $ASSUME_YES; then
  warn "First install with -y: using config/settings.yml as it is"
else
  echo " First install: a few questions about your station (Enter keeps the value shown)."
  python3 scripts/tools/settings.py setup || die "Setup questions stopped"
fi
python3 scripts/tools/settings.py merged config/.settings.merged.yml || die "Could not merge the settings"
python3 scripts/tools/validate_yaml.py config/.settings.merged.yml config/settings_schema.json \
  || die "Please fix config/settings.yml or config/settings.local.yml (see the errors above)"
ok "Settings OK"

step "Preparing Ansible"
if ! command -v ansible-playbook >/dev/null; then
  sudo apt-get update -qq && sudo apt-get install -qq -y ansible >/dev/null || die "Could not install Ansible"
fi
ok "$(ansible --version | head -1)"

step "Running Ansible (packages, SatDump, settings, web server)"
echo "   ${DIM}a few minutes on an upgrade, much longer on a first install${RESET}"
# compact output (ansible/callback_plugins/compact.py): one line per part, the tasks that changed
# something under it, and details only when a task fails
ANSIBLE_STDOUT_CALLBACK=compact ANSIBLE_CALLBACK_PLUGINS="$REPO/ansible/callback_plugins" \
ANSIBLE_PYTHON_INTERPRETER=auto_silent ANSIBLE_DEPRECATION_WARNINGS=false ANSIBLE_LOCALHOST_WARNING=false \
sudo_run ansible-playbook -i ansible/hosts --extra-vars "@config/.settings.merged.yml" ansible/site.yml \
  -e "target_user=$USER system_architecture=$arch" \
  || die "Ansible failed - see the task marked ✗ above"
ok "Ansible complete"
# settings changed on the web panel that waited for the install are applied now
rm -f config/.settings.pending.yml

. "$HOME/.raspberry-satwx.conf"

step "Updating the database"
"$SATWX_HOME/db_migrations/update_database.sh" || die "Database update failed"
ok "Database schema up to date"
# v2.8.0: pictures sorted into meteor/<SAT>/<date>, daily maps into
# daily/meteor, status files into live/ (does nothing once done; docs/folders.md)
# a Pi that ran Raspberry-Downlink before the split (v2.x, weather and amateur together): its
# Meteor and geostationary captures, files and settings come over once (import_from_downlink.py)
if imported=$(python3 "$SATWX_HOME/scripts/tools/import_from_downlink.py" data "$SATWX_HOME" 2>&1); then
  [ -n "$imported" ] && ok "From Raspberry-Downlink: $imported"
else
  warn "Bringing the captures over from Raspberry-Downlink failed: $imported"
fi
if sorted=$(python3 "$SATWX_HOME/scripts/tools/sort_files.py" "$IMAGE_OUTPUT" "$DB_FILE" 2>&1); then
  ok "Files in their folders: $sorted"
else
  echo "  WARN: sorting the files failed: $sorted"
fi
# v2.8.1 and v2.8.0 saved good Meteor passes as "no images" (they looked in the old flat folder),
# and v2.17.0–v2.17.3 saved none at all (migration 15 wasn't applied): put their rows right, and
# redraw the daily maps in step 7 when any were
REPAIRED=0
if repaired=$(python3 "$SATWX_HOME/scripts/tools/repair_meteor_rows.py" "$IMAGE_OUTPUT" "$DB_FILE" \
                "$SATWX_HOME/config/.settings.merged.yml" 2>&1); then
  ok "Meteor captures: $repaired"
  if [[ "$repaired" != 0\ * ]]; then REPAIRED=1; fi
else
  echo "  WARN: checking the Meteor captures failed: $repaired"
fi
# v1.16.0: earlier passes that the satellite itself spoiled (looked at once each)
if [ -f "$SATWX_HOME/tmp/orbit.tle" ]; then
  if spoiled=$(timeout 600 nice python3 "$SATWX_HOME/scripts/tools/carrier_backfill.py" "$IMAGE_OUTPUT" "$DB_FILE" \
                 "$SATWX_HOME/tmp/orbit.tle" "$LAT" "$LON" 2>&1); then
    ok "Weak passes checked: $spoiled"
  else
    echo "  WARN: checking the weak passes failed: $spoiled"
  fi
fi

step "Updating the web panel"
# mirror webpanel/ into the web root; keep the generated Config.php, the composer
# packages and the map's orbit file, which are not in the repo
rsync -a --delete --exclude /Config/ --exclude /vendor/ --exclude /App/Static/meteor.tle \
  "$SATWX_HOME"/webpanel/ "$WEB_HOME"/ || die "Copying the web panel failed"
cp -f "$SATWX_HOME"/VERSION "$WEB_HOME"/VERSION || die "Copying VERSION failed"   # shown in the footer
echo "$MACHINE" > "$WEB_HOME"/MACHINE || die "Writing MACHINE failed"                     # Lib\Lang
cp -f "$SATWX_HOME"/CHANGELOG.md "$WEB_HOME"/CHANGELOG.md || warn "Copying CHANGELOG.md failed"   # About > Changes
sudo chown -R "$USER":www-data "$WEB_HOME"/ || die "Setting web panel ownership failed"
composer install -q --no-interaction -d "$WEB_HOME"/ || die "composer install failed"
sudo_again      # Composer makes sudo forget the password
if [ "$ENABLE_NON_TLS" = true ]; then
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:${WEBPANEL_PORT}/passes")
  if [ "$code" = "200" ]; then ok "Web panel answers (HTTP 200)"; else warn "Web panel returned HTTP $code - check nginx and PHP"; fi
else
  ok "Web panel updated"
fi

step "Scheduling passes"
# reuse today's orbit data (CelesTrak limits repeat downloads); download it on a first run
sched_opt=""
# download TLEs when there are none, or the last download left them empty or broken
grep -q '^1 57166' "$SATWX_HOME/tmp/orbit.tle" 2>/dev/null && grep -q '^1 59051' "$SATWX_HOME/tmp/orbit.tle" &&
  grep -q '^1 59051' "$SATWX_HOME/tmp/weather.txt" 2>/dev/null || sched_opt="-t"
if ./scripts/schedule.sh $sched_opt; then ok "Passes scheduled"; else warn "The scheduler reported a problem - see $SATWX_LOG"; fi
if [ "${REPAIRED:-0}" -eq 1 ]; then ( setsid nohup nice -n 19 ./scripts/daily_map.sh --all >/dev/null 2>&1 </dev/null & ); fi
# the About page's update status (git fetch only; daily from cron too)
./scripts/update_check.sh >/dev/null 2>&1 || true
./scripts/space_weather.sh >/dev/null 2>&1 || true      # Home tab's Kp index (space_weather)
# Admin > Analytics' country table (page_analytics), 20 MB from db-ip.com, only when it's missing
[ -s "$(dirname "$DB_FILE" 2>/dev/null)/geoip.sqlite" ] || [ ! -f "$HOME/.raspberry-satwx.conf" ] ||
  ( setsid nohup nice -n 19 ./scripts/geoip_update.sh >/dev/null 2>&1 </dev/null & )

# one command updates every project on this computer; it also notes that this version is installed
scripts/tools/station_update.sh --installed satwx || warn "The station-update command could not be put in /usr/local/bin"

# ---- summary ------------------------------------------------------------------------
svc() { systemctl is-active --quiet "$1" && echo "${GREEN}$1${RESET}" || echo "${RED}$1 (stopped)${RESET}"; }
next=$(sqlite3 "$DB_FILE" "SELECT sat_name || ' at ' || strftime('%d/%m %H:%M', pass_start, 'unixepoch', 'localtime')
                                   || ', max ' || max_elev || '°'
                            FROM predict_passes WHERE pass_start > strftime('%s','now') AND is_active = 1
                            ORDER BY pass_start LIMIT 1;" 2>/dev/null)
# the station's receiver on USB (receiver_type in the settings)
receiver=$(grep -E "^RECEIVER_TYPE=" "$HOME/.raspberry-satwx.conf" 2>/dev/null | cut -d= -f2 | tr -d "'\"")
case "$receiver" in
  airspy_mini|airspy_r2)    usb_id="1d50:60a1";          sdr_name="Airspy" ;;
  airspy_hf_plus_discovery) usb_id="03eb:800c";          sdr_name="Airspy HF+" ;;
  hackrf)                   usb_id="1d50:6089|1d50:cc15"; sdr_name="HackRF" ;;
  sdrplay|mirisdr)          usb_id="1df7:|2040:d300";    sdr_name="Mirics/SDRplay" ;;
  *)                        usb_id="RTL28|0bda:28";      sdr_name="RTL-SDR" ;;
esac
sdr=$(lsusb 2>/dev/null | grep -iE "$usb_id" | head -1)
if [ "$receiver" == "rtltcp" ]; then         # an RTL-SDR on another computer: does its rtl_tcp answer?
  tcp=$(grep -E "^RTLTCP_ADDRESS=" "$HOME/.raspberry-satwx.conf" 2>/dev/null | cut -d= -f2- | tr -d "'\"")
  tcp=${tcp:-127.0.0.1:1234}; [[ "$tcp" == *:* ]] || tcp="$tcp:1234"
  sdr=""; sdr_name="rtl_tcp server at $tcp"
  timeout 3 bash -c "exec 3<>/dev/tcp/${tcp%%:*}/${tcp##*:}" 2>/dev/null && sdr="ID rtl_tcp server at $tcp"
fi
secs=$(( $(date +%s) - START ))

echo ""
echo "${BOLD}${GREEN}✓ Install/upgrade complete${RESET} in $((secs / 60)) min $((secs % 60)) s"
echo "   Machine   : $(python3 scripts/tools/machine.py full)"
echo "   Web panel : http://$(hostname -I | awk '{print $1}'):${WEBPANEL_PORT}   (public name: ${WEB_SERVER_NAME})"
# HTTPS (enable_tls / tls_auto): served when its site is enabled
if [ -L /etc/nginx/sites-enabled/default-tls ]; then
  echo "   HTTPS     : ${GREEN}on${RESET} https://${WEB_SERVER_NAME}:${WEBPANEL_TLS_PORT:-443} ${DIM}$( [ -x /usr/local/sbin/sw1-tls ] && sudo /usr/local/sbin/sw1-tls status 2>/dev/null | cut -d: -f2-)${RESET}"
elif [ "${TLS_AUTO:-false}" == "true" ] || [ "${ENABLE_TLS:-false}" == "true" ]; then
  echo "   HTTPS     : ${YELLOW}waiting for its certificate${RESET} - see /log, then run the install again"
fi
if [ -n "$next" ]; then echo "   Next pass : $next"
else echo "   Next pass : ${YELLOW}none scheduled${RESET} - run ${BOLD}./scripts/schedule.sh -t${RESET} and see /log (it also retries at boot and at 00:01)"; fi
if [ -n "$sdr" ]; then echo "   SDR       : ${GREEN}found${RESET} ${DIM}${sdr#*ID }${RESET}"
elif [ "$receiver" == "rtltcp" ]; then echo "   SDR       : ${YELLOW}no answer from the ${sdr_name}${RESET} (is rtl_tcp running there?)"
else echo "   SDR       : ${YELLOW}no ${sdr_name} found on USB${RESET}"; fi
php_fpm=$(systemctl list-unit-files --no-legend 'php*-fpm.service' 2>/dev/null | awk '{print $1}' | sort -V | tail -1)
php_fpm=${php_fpm%.service}
[ "$receiver" == "sdrplay" ] && sdrplay_svc=" $(svc sdrplay)"
# the time service: ntpsec, or the Pi's own chrony / openntpd, which the install leaves alone
timed=ntpsec
for t in chrony openntpd; do systemctl list-unit-files --no-legend "$t.service" 2>/dev/null | grep -q . && timed=$t && break; done
echo "   Services  : $(svc nginx) $(svc "${php_fpm:-php-fpm}") $(svc atd) $(svc $timed)${sdrplay_svc}"
echo "   Log       : $LOG"
echo "   Update    : ${BOLD}station-update${RESET}  ${DIM}(every Raspberry project on this ${MACHINE})${RESET}"

if [ "$install_type" == 'install' ]; then
  echo ""
  echo " ${YELLOW}* First install: reloading the SDR udev rules and running the checks${RESET}"
  sudo udevadm control --reload-rules && sudo udevadm trigger
  scripts/tools/verification_tool/verification.sh quick
  if $NO_REBOOT; then
    warn "Reboot before the first pass so the SDR drivers load: sudo reboot"
  elif ask "Reboot now (needed after a first install)?"; then
    sudo reboot
  else
    warn "Reboot before the first pass: sudo reboot"
  fi
fi
