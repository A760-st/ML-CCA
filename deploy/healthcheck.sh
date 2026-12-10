#!/usr/bin/env sh
set -eu
url="${1:-http://127.0.0.1:8501/_stcore/health}"
if command -v curl >/dev/null 2>&1; then
  curl --fail --silent --show-error --max-time 5 "$url"
  printf '\n'
else
  python3 - "$url" <<'PY'
import sys
from urllib.request import urlopen
with urlopen(sys.argv[1], timeout=5) as response:
    if response.status != 200:
        raise SystemExit(f"Health check failed: HTTP {response.status}")
    print(response.read().decode("utf-8", "replace"))
PY
fi
