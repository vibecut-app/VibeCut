#!/bin/zsh
# Runs every tests/test_*.py on its own (the repo's convention), offline, no keys.
# usage: qa/run_existing_tests.sh [outdir]   -> outdir/summary.tsv
cd "$(dirname "$0")/.."
OUT=${1:-/tmp/vcqa/logs}; mkdir -p $OUT; : > $OUT/summary.tsv
export VIBECUT_BED=0 OPENAI_API_KEY= ANTHROPIC_API_KEY= ANTHROPIC_AUTH_TOKEN= SUPABASE_URL= SUPABASE_ANON_KEY= YOUTUBE_CLIENT_ID=
PY=${PY:-.venv/bin/python}
run() { f=$1; n=$(basename $f .py); s=$(date +%s)
  VIBECUT_CACHE=$(mktemp -d /tmp/vcqa/t-$n-XXXX) perl -e 'alarm 900; exec @ARGV' $PY $f > $OUT/$n.log 2>&1; rc=$?
  echo "$n\t$rc\t$(( $(date +%s)-s ))s" >> $OUT/summary.tsv }
for f in tests/test_*.py; do
  while (( $(jobs -r | wc -l) >= ${JOBS:-4} )); do sleep 0.5; done
  run $f &
done; wait
sort $OUT/summary.tsv -o $OUT/summary.tsv
awk -F'\t' '{if($2==0)p++; else f++} END{print "pass",p,"fail",f}' $OUT/summary.tsv
