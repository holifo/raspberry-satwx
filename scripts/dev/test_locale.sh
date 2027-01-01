#!/bin/bash
# The programs keep decimal points and English dates on a system set to German or Czech (common.sh,
# v1.16.0). Needs localedef (package locales); skipped without it.
cd "$(dirname "$0")/../.." || exit 1
command -v localedef >/dev/null && [ -f /usr/share/i18n/locales/de_DE ] || { echo "locale tests: skipped (no localedef)"; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
localedef -i de_DE -f UTF-8 "$T/de_DE.UTF-8" >/dev/null 2>&1
# only the lines at the top, before the functions
sed -n '/^if \[ -n "${LC_ALL/,/^export LC_NUMERIC/p' scripts/common.sh > "$T/top.sh"
bad=0
for var in LC_ALL LANG; do
  got=$(env -u LC_ALL LOCPATH="$T" "$var=de_DE.UTF-8" bash -c ". '$T/top.sh'; printf '%.1f ' 49.6; date -d 2026-12-24 +%b")
  [ "$got" == "49.6 Dec" ] || { echo "FAIL: $var=de_DE.UTF-8 gives '$got'"; bad=1; }
done
[ "$(env LOCPATH="$T" LC_ALL=de_DE.UTF-8 date -d 2026-12-24 +%b)" == "Dez" ] || echo "note: the made German formats are not in use here, the test says little"
[ $bad -eq 0 ] && echo "locale tests: passed"
exit $bad
