#!/usr/bin/env bash
# E63–79. Every Python entry point below reads only files on disk.
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-public}" in
  public|all) ;;
  *) echo "usage: bash scripts/replay_leads.sh [public|all]" >&2; exit 2 ;;
esac

replay_study() {
  printf '%-24s' "$1 $2"
  .venv/bin/python -m "storybench.validate.$1" "$2" > /dev/null
  echo 'ok'
}

# Requires Rscript plus the chapter ratings, narrative files and frozen encoder.
replay_study chapters report
replay_study panels report
replay_study held_chapters report
replay_study narrative predict
replay_study narrative report
replay_study thirds report
replay_study installments report

if [ "${1:-public}" = all ]; then
  # Never call a writer, live client or local inference server to replace missing data.
  replay_study leads report
  replay_study rewrites report
  replay_study library report
  replay_study verify_library report
  replay_study verify_library coverage
  replay_study loopback report
  replay_study pivot report
  replay_study sufficiency report
  replay_study sufficiency cues
  replay_study rule_swap report
fi
