#!/bin/sh
# Any harness command:  ./harness.sh status -C /path/to/project
for py in python3 python; do
  # -c "" rejects placeholders such as the Windows Store python3 alias
  if "$py" -c "" >/dev/null 2>&1; then exec "$py" "$(dirname "$0")/harness_run.py" "$@"; fi
done
echo "Python 3.10 or newer is required" >&2
exit 4
