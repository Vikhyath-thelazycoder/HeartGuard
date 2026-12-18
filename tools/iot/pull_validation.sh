#!/usr/bin/env bash
# Copy the T-18.10 validation log from a phone (debug build) into reports/iot/data/<role>/.
# First tap Live -> Demo -> "Export validation log" on that phone.
# Usage: tools/iot/pull_validation.sh patient|caregiver [adb-serial]
set -euo pipefail
role="${1:?usage: $0 patient|caregiver [adb-serial]}"
case "$role" in patient|caregiver) ;; *) echo "role must be patient or caregiver" >&2; exit 2 ;; esac
adb_cmd=(adb)
[[ $# -ge 2 ]] && adb_cmd+=(-s "$2")
root="$(cd "$(dirname "$0")/../.." && pwd)"
out="$root/reports/iot/data/$role"
mkdir -p "$out"
for f in app_alarms.csv app_uploads.csv app_pushes.csv app_wear.csv; do
  "${adb_cmd[@]}" exec-out run-as dev.heartguard.app cat "files/validation/$f" > "$out/$f"
  echo "  $out/$f ($(($(wc -l < "$out/$f") - 1)) rows)"
done
