# sudo for the install (sourced by install_and_upgrade.sh; the same file in all three projects).
# sudo remembers a password for one terminal only, and Ansible runs its commands outside it: where sudo
# asks for a password, Ansible needs it too. It is asked for once, here. It stays in this shell's memory
# and goes to Ansible through a named pipe: never in a file, a command line, the environment or the log.

SUDO_PASSWORD=

# sudo_start: sudo's rights for this run; asks for the password when Ansible will need it. 1 = no rights
sudo_start() {
  local try pw
  if setsid -w sudo -n true < /dev/null > /dev/null 2>&1; then sudo -v; return; fi
  for try in 1 2 3; do
    { IFS= read -r -s -p "[sudo] password for $USER: " pw < /dev/tty; } 2>&1 || return 1
    echo ""
    if printf '%s\n' "$pw" | sudo -S -p '' -v 2>/dev/null; then SUDO_PASSWORD=$pw; return 0; fi
    echo "Sorry, try again."
  done
  return 1
}

# sudo_run COMMAND…: runs ansible-playbook with the password, when there is one
sudo_run() {
  [ -n "$SUDO_PASSWORD" ] || { "$@"; return; }
  local dir rc writer
  dir=$(mktemp -d) && mkfifo -m 600 "$dir/pw" || return 1
  { printf '%s\n' "$SUDO_PASSWORD" > "$dir/pw"; } 9>&- &
  writer=$!
  ANSIBLE_BECOME_PASSWORD_FILE="$dir/pw" "$@"; rc=$?
  kill "$writer" 2>/dev/null; wait "$writer" 2>/dev/null
  rm -rf "$dir"
  return $rc
}

# sudo_again: after "composer install", which makes sudo forget the password (sudo -K) on every start
sudo_again() {
  [ -z "$SUDO_PASSWORD" ] || printf '%s\n' "$SUDO_PASSWORD" | sudo -S -p '' -v 2>/dev/null
}
