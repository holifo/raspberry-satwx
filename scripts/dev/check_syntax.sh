#!/bin/bash
#
# Syntax checks for the whole repo (v2.17.0; GitHub Actions runs it, .github/workflows/checks.yml):
# bash -n on every shell script, php -l on the web panel, py_compile on the Python, node --check on
# the site's JavaScript, every JSON file parsed, the settings against their schema, and
# scripts/dev/unit_tests.py (v1.6.0).
#
#   scripts/dev/check_syntax.sh      prints the failures; exit 1 if there are any

cd "$(dirname "$0")/../.." || exit 1
bad=0
fail() { echo "FAIL $1"; bad=1; }
n=0
while IFS= read -r -d '' f; do n=$((n + 1)); bash -n "$f" 2>/dev/null || fail "bash -n $f"; done \
  < <(git ls-files -z '*.sh' ansible/roles/webserver/files/sw1-tls)
echo "shell: $n files"
n=0
while IFS= read -r -d '' f; do n=$((n + 1)); php -l "$f" >/dev/null 2>&1 || fail "php -l $f"; done \
  < <(git ls-files -z 'webpanel/*.php')
echo "php: $n files"
n=0
while IFS= read -r -d '' f; do n=$((n + 1)); python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])' "$f" 2>/dev/null || fail "python $f"; done \
  < <(git ls-files -z '*.py')
echo "python: $n files"
if command -v node >/dev/null; then
  n=0
  while IFS= read -r -d '' f; do n=$((n + 1)); node --check "$f" 2>/dev/null || fail "node --check $f"; done \
    < <(git ls-files -z 'webpanel/public/*.js')
  echo "javascript: $n files"
fi
n=0
while IFS= read -r -d '' f; do n=$((n + 1)); python3 -c 'import json, sys; json.load(open(sys.argv[1]))' "$f" 2>/dev/null || fail "json $f"; done \
  < <(git ls-files -z '*.json')
echo "json: $n files"
# every schema update must be in update_database.sh's list, or a station never gets it (migration
# 15 was missing in v2.17.0–v2.17.3: test_webpanel.sh applies them all, the Pi only the listed ones)
for f in db_migrations/[0-9]*.sql; do
  grep -q "\"$(basename "$f") " db_migrations/update_database.sh || fail "$(basename "$f") is not in db_migrations/update_database.sh"
done
python3 -I scripts/tools/validate_yaml.py config/settings.yml config/settings_schema.json >/dev/null || fail "config/settings.yml against the schema"
# the quick tests of parts that broke before (rtlsdr_list.py arguments, FORM, changelog, …)
ut=$(python3 scripts/dev/unit_tests.py 2>&1) || fail "scripts/dev/unit_tests.py"
grep -E "^(FAIL|unit tests)" <<< "$ut"
# the admin sign-in, and what the uninstall leaves for the sibling projects (v1.8.1)
if php -m 2>/dev/null | grep -q '^sqlite3$'; then php scripts/dev/test_security.php || fail "scripts/dev/test_security.php"; fi
scripts/dev/test_uninstall.sh || fail "scripts/dev/test_uninstall.sh"
python3 scripts/dev/test_machine.py || fail "scripts/dev/test_machine.py"
scripts/dev/test_station_update.sh || fail "station-update"
scripts/dev/test_sudo_password.sh || fail "scripts/dev/test_sudo_password.sh"
scripts/dev/test_locale.sh || fail "scripts/dev/test_locale.sh"
python3 scripts/dev/test_rotator.py || fail "scripts/dev/test_rotator.py"
python3 -I scripts/dev/test_lang.py || fail "texts missing in a language"
scripts/dev/lint_js.sh || fail "undefined names in scripts"
[ $bad -eq 0 ] && echo "All syntax checks passed"
exit $bad
