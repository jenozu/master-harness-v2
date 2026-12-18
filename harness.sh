#!/bin/sh
# Any harness command:  ./harness.sh status -C /path/to/project
exec "$(command -v python3 || command -v python)" "$(dirname "$0")/harness_run.py" "$@"
