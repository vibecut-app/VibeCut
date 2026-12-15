#!/bin/bash
# Release verification for integration/private-beta. Rerun after every merge.
#
#   release/verify.sh            core checks: backend compiles and starts, frontend compiles
#                                and its tests pass, the core Python tests pass
#   release/verify.sh --full     the same, with every tests/test_*.py
#   release/verify.sh --quick    no Python tests (compile, start, frontend only)
#   release/verify.sh tests/test_make.py tests/test_cutplan.py    those tests instead of the core set
#
# Exit 0 only when every required check passed. Optional parts (research engine, anything
# marked experimental) are reported and never fail the run.
# Nothing here spends money or reaches a paid model: keys are blanked and the bed is offline.
# A report is written to release/last-verify.md.

set -u
cd "$(dirname "$0")/.."
ROOT=$(pwd)
MAIN=$(cd "$(git rev-parse --git-common-dir)/.." && pwd)        # the main checkout (owns .venv and node_modules)
PY="${VIBECUT_PY:-}"
[ -z "$PY" ] && for c in "$ROOT/.venv/bin/python" "$MAIN/.venv/bin/python"; do [ -x "$c" ] && PY="$c" && break; done
[ -z "$PY" ] && PY=python3
JOBS="${VERIFY_JOBS:-4}"
TEST_TIMEOUT="${VERIFY_TEST_TIMEOUT:-600}"
PORT="${VERIFY_PORT:-$(python3 -c "import socket; s=socket.socket(); s.bind((\"127.0.0.1\",0)); print(s.getsockname()[1])")}"   # a free port: other sessions run servers too
OUT=$(mktemp -d /tmp/vibecut-verify.XXXXXX)
REPORT="$ROOT/release/last-verify.md"

# no key reaches anything, no network for music, no AI
export OPENAI_API_KEY="" ANTHROPIC_API_KEY="" GEMINI_API_KEY="" YOUTUBE_API_KEY="" SUPABASE_URL="" SUPABASE_ANON_KEY=""
export VIBECUT_BED=0 VIBECUT_MOMENTS=0 PYTHONDONTWRITEBYTECODE=1

MODE=core; TESTS=()
for a in "$@"; do
  case "$a" in
    --full) MODE=full ;;
    --quick) MODE=quick ;;
    *) MODE=named; TESTS+=("$a") ;;
  esac
done

# The tests that cover what the beta ships: Make, the board, export, the app's API, and each
# integrated area's own tests (added to this list as the area is merged; missing files are skipped).
CORE="
tests/test_board.py tests/test_make.py tests/test_vlog.py tests/test_beats.py tests/test_export.py
tests/test_audiomix.py tests/test_overlays.py tests/test_story.py tests/test_editorial.py
tests/test_brief.py tests/test_format.py tests/test_projects.py tests/test_share.py tests/test_launchlog.py
tests/test_reading.py tests/test_cutplan.py tests/test_screening.py tests/test_direct.py tests/test_knowledge.py tests/test_direct_api.py tests/test_hosted_gateway.py tests/test_upload_safety.py
tests/test_sample_footage.py tests/test_beta.py tests/test_hosted.py tests/test_perf.py
"

FAILED=0
ROWS=""
row() { ROWS="$ROWS| $1 | $2 | $3 |"$'\n'; printf '%-8s %-42s %s\n' "$2" "$1" "$3"; [ "$2" = "FAIL" ] && FAILED=$((FAILED + 1)); return 0; }

echo "== $(git rev-parse --abbrev-ref HEAD) @ $(git rev-parse --short HEAD)   mode: $MODE   python: $PY"
DIRTY=$(git status --porcelain | grep -v '^?? release/last-verify.md' | wc -l | tr -d ' ')

# 1. the backend compiles
if "$PY" -m compileall -q web/backend cutgrammar polish taste >"$OUT/compile.log" 2>&1; then row "python compiles" PASS ""; else row "python compiles" FAIL "$(tail -1 "$OUT/compile.log")"; fi

# 2. the backend imports and starts, and answers on a scratch cache
if "$PY" -c "import web.backend.app" >"$OUT/import.log" 2>&1; then row "backend imports" PASS ""; else row "backend imports" FAIL "$(tail -1 "$OUT/import.log" | cut -c1-120)"; fi
SCRATCH="$OUT/cache"; mkdir -p "$SCRATCH"
VIBECUT_CACHE="$SCRATCH" VIBECUT_EXPORTS="$OUT/exports" VIBECUT_PORT="$PORT" "$PY" -m web.backend >"$OUT/server.log" 2>&1 &
SERVER=$!
UP=""
for _ in $(seq 1 60); do
  if curl -sf -o "$OUT/projects.json" "http://127.0.0.1:$PORT/api/projects"; then UP=1; break; fi
  kill -0 $SERVER 2>/dev/null || break
  sleep 0.5
done
if [ -n "$UP" ]; then
  row "backend starts (/api/projects)" PASS ""
  for path in /api/session /api/ai /api/capabilities /; do
    code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT$path")
    case "$code" in 2*|3*) row "GET $path" PASS "$code" ;; 404) row "GET $path" SKIP "404 (not in this build)" ;; 409) row "GET $path" PASS "409 (no video open)" ;; *) row "GET $path" FAIL "$code" ;; esac
  done
else
  row "backend starts (/api/projects)" FAIL "$(tail -2 "$OUT/server.log" | tr '\n' ' ' | cut -c1-160)"
fi
kill $SERVER 2>/dev/null; wait $SERVER 2>/dev/null

# 3. the frontend compiles and its tests pass
FE="$ROOT/web/frontend"
if [ ! -e "$FE/node_modules" ] && [ -d "$MAIN/web/frontend/node_modules" ]; then ln -s "$MAIN/web/frontend/node_modules" "$FE/node_modules"; fi
if [ -e "$FE/node_modules" ]; then
  if cmp -s "$FE/package.json" "$MAIN/web/frontend/package.json" || [ ! -L "$FE/node_modules" ]; then :; else row "frontend dependencies" FAIL "package.json differs from the checkout node_modules was installed for: run npm install"; fi
  if (cd "$FE" && npx --no-install tsc -b) >"$OUT/tsc.log" 2>&1; then row "frontend types (tsc)" PASS ""; else row "frontend types (tsc)" FAIL "$(grep -c 'error TS' "$OUT/tsc.log") errors; first: $(grep -m1 'error TS' "$OUT/tsc.log" | cut -c1-120)"; fi
  if (cd "$FE" && npx --no-install vite build) >"$OUT/vite.log" 2>&1; then row "frontend build (vite)" PASS ""; else row "frontend build (vite)" FAIL "$(tail -1 "$OUT/vite.log" | cut -c1-120)"; fi
  if (cd "$FE" && npm test --silent) >"$OUT/fetest.log" 2>&1; then row "frontend tests" PASS "$(grep -m1 '^# pass' "$OUT/fetest.log")"; else row "frontend tests" FAIL "$(grep -m1 '^# fail' "$OUT/fetest.log")"; fi
else
  row "frontend" FAIL "no node_modules (npm install in web/frontend)"
fi

# 4. the Python tests, each on its own as the repo runs them
case "$MODE" in
  quick) LIST="" ;;
  full) LIST=$(ls tests/test_*.py) ;;
  named) LIST="${TESTS[*]}" ;;
  *) LIST="$CORE" ;;
esac
one() {  # run one test file; a failure is a non-zero exit, a traceback, or a FAIL line
  t="$1"; log="$OUT/$(basename "$t").log"
  [ -f "$t" ] || { echo "SKIP|$t|not in this build"; return; }
  start=$(date +%s)
  "$PY" - "$t" "$TEST_TIMEOUT" >"$log" 2>&1 <<'EOF'
import subprocess, sys
try:
    r = subprocess.run([sys.executable, sys.argv[1]], timeout=float(sys.argv[2]), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    sys.stdout.buffer.write(r.stdout); sys.exit(r.returncode)
except subprocess.TimeoutExpired as e:
    sys.stdout.buffer.write(e.stdout or b""); print("\nTIMEOUT"); sys.exit(124)
EOF
  code=$?; secs=$(( $(date +%s) - start ))
  if [ $code -eq 124 ]; then echo "FAIL|$t|timed out after ${TEST_TIMEOUT}s"
  elif [ $code -ne 0 ]; then echo "FAIL|$t|exit $code: $(grep -v '^\s*$' "$log" | tail -1 | cut -c1-110)"
  elif grep -qE '^\s*(FAIL|FAILED)\b|^\s*[0-9]+ FAILED|Traceback \(most recent call last\)' "$log"; then echo "FAIL|$t|$(grep -cE '^\s*(FAIL|FAILED)\b' "$log") failing checks; first: $(grep -m1 -E '^\s*(FAIL|FAILED)\b|^\s*[0-9]+ FAILED' "$log" | cut -c1-110)"
  else echo "PASS|$t|${secs}s"; fi
}
export -f one; export PY OUT TEST_TIMEOUT
if [ -n "$LIST" ]; then
  echo "$LIST" | tr ' ' '\n' | grep . | xargs -P "$JOBS" -I{} bash -c 'one {}' >"$OUT/tests.txt"
  # a busy machine makes tests time out waiting for their own fixtures: what failed is run once more, alone
  if [ "${VERIFY_RETRY:-1}" = 1 ] && grep -q '^FAIL' "$OUT/tests.txt"; then
    grep '^FAIL' "$OUT/tests.txt" | cut -d'|' -f2 >"$OUT/retry.list"
    grep -v '^FAIL' "$OUT/tests.txt" >"$OUT/tests.kept"
    while read -r t; do one "$t" | sed 's/^PASS|\(.*\)$/PASS|\1 (on a second run, alone)/'; done <"$OUT/retry.list" >"$OUT/tests.retry"
    cat "$OUT/tests.kept" "$OUT/tests.retry" >"$OUT/tests.txt"
  fi
  sort -t'|' -k2 "$OUT/tests.txt" >"$OUT/tests.sorted"
  while IFS='|' read -r st t note; do row "$t" "$st" "$note"; done <"$OUT/tests.sorted"
fi

# 5. optional parts: reported, never required
opt() { if "$PY" -c "$2" >"$OUT/opt.log" 2>&1; then row "optional: $1" PASS "$(tail -1 "$OUT/opt.log" | cut -c1-100)"; else row "optional: $1" "N/A" "$(tail -1 "$OUT/opt.log" | cut -c1-110)"; fi; }
opt "research engine imports" "import creative_research; print('importable')"
opt "director runs with no research provider" "
from web.backend import knowledge
print('knowledge provider:', (knowledge.guidance({'direction': 'dayreel', 'format': 'tall', 'seconds': 60, 'footage': {}}) or {}).get('source', 'none'))"

PASSED=$(printf '%s' "$ROWS" | grep -c '| PASS |')
SKIPPED=$(printf '%s' "$ROWS" | grep -c '| SKIP |')
{
  echo "# Release verification"
  echo
  echo "- Branch: \`$(git rev-parse --abbrev-ref HEAD)\`"
  echo "- Commit: \`$(git rev-parse HEAD)\`$([ "$DIRTY" != 0 ] && echo " (+ $DIRTY uncommitted files)")"
  echo "- When: $(date '+%Y-%m-%d %H:%M %Z')"
  echo "- Mode: $MODE"
  echo "- Result: **$([ $FAILED -eq 0 ] && echo PASS || echo "FAIL ($FAILED)")**: $PASSED passed, $FAILED failed, $SKIPPED skipped"
  echo
  echo "| Check | Result | Note |"
  echo "| --- | --- | --- |"
  printf '%s' "$ROWS"
} >"$REPORT"
echo
echo "== $PASSED passed, $FAILED failed, $SKIPPED skipped   logs: $OUT   report: release/last-verify.md"
[ $FAILED -eq 0 ]
