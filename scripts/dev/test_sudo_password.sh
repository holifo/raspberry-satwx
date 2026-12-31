#!/bin/bash
# The install where sudo asks for a password, and where it doesn't (scripts/tools/sudo_password.sh; run by
# check_syntax.sh; the same file in all three projects). A made-up sudo stands in for the real one.
cd "$(dirname "$0")/../.." || exit 1
command -v script >/dev/null || { echo "sudo password tests: skipped (no script command)"; exit 0; }
bad=0 PW=$'a b\\c "$x\' é'
fail() { echo "FAIL $1"; bad=1; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/bin" "$T/tmp"
cat > "$T/bin/sudo" <<'X'
#!/bin/bash
echo "sudo $*" >> "$T/calls"
[ -e "$T/nopasswd" ] && exit 0
case " $* " in
  *" -n "*) exit 1 ;;
  *" -S "*) IFS= read -r p; [ "$p" = "$PW" ] && touch "$T/ticket" ;;
  *" -K "*) rm -f "$T/ticket" ;;
  *) [ -e "$T/ticket" ] ;;
esac
X
cat > "$T/bin/fake-ansible" <<'X'
#!/bin/bash
[ -n "$ANSIBLE_BECOME_PASSWORD_FILE" ] && got=$(cat "$ANSIBLE_BECOME_PASSWORD_FILE")
printf '%s' "$got" > "$T/got"
env > "$T/env"; echo "$OTHER $*" > "$T/args"
exit "${RC:-0}"
X
chmod +x "$T/bin/"*
cat > "$T/run.sh" <<'X'
. scripts/tools/sudo_password.sh
sudo_start || exit 9
OTHER=kept sudo_run fake-ansible one "two three" || exit
sudo -K; sudo_again      # as Composer does, and what the install does after it
sudo last-step || exit 7
X
export T PW TMPDIR="$T/tmp" PATH="$T/bin:$PATH"
# go TYPED…: the run in a terminal of its own, with these lines typed; its exit code is the answer
go() { rm -f "$T"/{calls,got,env,args,ticket}; printf '%s\n' "$@" | script -qec "bash $T/run.sh" /dev/null > "$T/out" 2>&1; }

go "$PW"; rc=$?
[ $rc -eq 0 ] && [ "$(cat "$T/got" 2>/dev/null)" = "$PW" ] || fail "a password asked for doesn't reach Ansible (exit $rc)"
[ "$(cat "$T/args" 2>/dev/null)" = "kept one two three" ] || fail "the command's arguments or settings are lost"
grep -qF "$PW" "$T/env" 2>/dev/null && [ "$(grep -cF "$PW" "$T/env")" -gt 1 ] && fail "the password is in Ansible's environment"
grep -qF "$PW" "$T/calls" && fail "the password is on a command line"
[ -z "$(ls -A "$T/tmp")" ] || fail "something is left in the temporary folder"

go wrong "$PW"; rc=$?
[ $rc -eq 0 ] && [ "$(cat "$T/got" 2>/dev/null)" = "$PW" ] || fail "a wrong password can't be typed again (exit $rc)"
go wrong wrong wrong; rc=$?
[ $rc -eq 9 ] && [ ! -e "$T/args" ] || fail "three wrong passwords don't stop it (exit $rc)"

RC=4 go "$PW"; rc=$?
[ $rc -eq 4 ] || fail "Ansible's failure is lost (exit $rc)"

touch "$T/nopasswd"
go ""; rc=$?
[ $rc -eq 0 ] && ! grep -q "ANSIBLE_BECOME_PASSWORD_FILE" "$T/env" && ! grep -qi "password" "$T/out" || fail "it asks although sudo needs no password (exit $rc)"
rm "$T/nopasswd"
timeout 10 setsid -w bash "$T/run.sh" < /dev/null > "$T/out" 2>&1; rc=$?
[ $rc -eq 9 ] || fail "without a terminal it doesn't stop at once (exit $rc)"

grep -q '^sudo_start || die' install_and_upgrade.sh && grep -q '^sudo_run ansible-playbook ' install_and_upgrade.sh &&
  grep -A1 '^composer install' install_and_upgrade.sh | grep -q '^sudo_again' || fail "the installer doesn't use it"
[ $bad -eq 0 ] && echo "sudo password tests: passed"
exit $bad
