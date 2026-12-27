#!/usr/bin/env bash
# Download the human-rated validation datasets into data/external/ (not in git).
# Safe to re-run: files already present are kept. `fetch_data.sh judge` gets only what the judge test needs.
set -euo pipefail
cd "$(dirname "$0")/.."

fetch() {  # url destination
  if [ -s "$2" ]; then echo "have    $2"; return; fi
  mkdir -p "$(dirname "$2")"
  curl -fsSL --retry 3 -o "$2.part" "$1"
  mv "$2.part" "$2"
  echo "fetched $2"
}

if [ "${1:-}" = cliffhangers ]; then
  # Schibler, Hahn & Green, OSF f4kv5. E77 verifies both released CSV digests.
  fetch https://osf.io/download/h7ztw/ data/external/cliffhangers/study1_data.csv
  fetch https://osf.io/download/xkq2y/ data/external/cliffhangers/study2_data.csv
  exit 0
fi

if [ "${1:-}" = narrative ]; then
  # SemEval 2026 Task 4. Wikipedia summaries CC BY-SA 4.0, labels CC0.
  release=https://raw.githubusercontent.com/narrative-similarity-task/narrative-similarity-dataset/ef7375dd08172c804ffa6706aa94d003e59f5015/test/labels
  for track in a b; do
    file=test_track_${track}_labels.jsonl
    fetch "$release/$file" "data/external/narrative/$file"
  done
  exit 0
fi

if [ "${1:-}" = chapters ]; then
  # Hopp et al. (ACL 2025), CC BY-NC 4.0, ratings only. The E66 loader verifies the hash.
  fetch https://raw.githubusercontent.com/manuelhopp/pers_homol_data/a27ad8f43a88f6502232093e6c17a1f286ffd1d9/data/user_engagement_data.RData \
    data/external/hopp/user_engagement_data.RData
  exit 0
fi

fetch https://huggingface.co/datasets/SAA-Lab/LitBench-Test-Release/resolve/main/data/train-00000-of-00001.parquet \
  data/external/litbench/test-release.parquet
if [ "${1:-}" = trajectory ]; then
  fetch https://huggingface.co/datasets/SAA-Lab/LitBench-Train/resolve/079a36dd2d56185f76cf466a08a05dda146795dd/data/train-00000-of-00001.parquet \
    data/external/litbench/train.parquet
  exit 0
fi
if [ "${1:-}" = passages ]; then
  encoder=https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41
  fetch "$encoder/onnx/model.onnx" data/external/minilm/model.onnx
  fetch "$encoder/tokenizer.json" data/external/minilm/tokenizer.json
else
  for i in 1 2; do
    fetch https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/resolve/main/WP_bench_english-$i.json \
      data/external/wpb/WP_bench_english-$i.json
  done
  fetch https://huggingface.co/datasets/kahuja/flawed-fictions/resolve/main/data/flawed_fictions_cf_negs-00000-of-00001.parquet \
    data/external/flawed-fictions/cf_negs.parquet
  if [ "${1:-}" = judge ]; then exit 0; fi  # all that `storybench judge-test` needs
fi

fetch https://raw.githubusercontent.com/dig-team/hanna-benchmark-asg/main/hanna_stories_annotations.csv \
  data/external/hanna/hanna_stories_annotations.csv
for k in human_rewrite ai_original; do  # CC BY-NC-SA 4.0
  fetch https://huggingface.co/datasets/rishanthrajendhran/TwiceTold/resolve/main/data/$k.parquet \
    data/external/twicetold/$k.parquet
done
same=https://raw.githubusercontent.com/thennal10/narrative-similarity/main  # no licence given: local use only
fetch $same/automated_annotations/gpt-5/closed_source_models.jsonl data/external/samestories/gpt5_closed.jsonl
for k in india nigeria; do
  fetch $same/human_annotations/annotation_$k.json data/external/samestories/annotation_$k.json
done
if [ "${1:-}" = passages ]; then exit 0; fi
fetch https://raw.githubusercontent.com/jenna-russell/storyscope/main/data/storyscope_features.parquet \
  data/external/storyscope/features.parquet
fetch https://raw.githubusercontent.com/jenna-russell/storyscope/main/data/stories_dev.parquet \
  data/external/storyscope/stories_dev.parquet

# Narrative surprise endings (CC0, doi:10.5683/SP3/TOXZSQ)
ns=data/external/narrative-surprise
fetch "https://borealisdata.ca/api/access/datafile/892056?format=original" $ns/ratings.csv
for f in 892053:Stems 892057:Endings_H 892054:Endings_F 892051:Endings_Z; do
  fetch "https://borealisdata.ca/api/access/datafile/${f%%:*}" $ns/${f#*:}.zip
  [ -d "$ns/${f#*:}" ] || unzip -q "$ns/${f#*:}.zip" -d $ns
done

# Arena votes of 2025 (prompts CC-BY-4.0). 2 GB, so only with ARENA=1
if [ "${ARENA:-0}" = 1 ]; then
  for i in 0 1 2 3 4 5 6; do
    fetch https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k/resolve/main/data/train-0000$i-of-00007.parquet data/external/arena140k/p$i.parquet
  done
  fetch https://huggingface.co/datasets/lmarena-ai/arena-human-preference-100k/resolve/main/data/arena-explorer-preference-100k.parquet data/external/arena100k/votes.parquet
  fetch https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset/resolve/main/text_style_control/full-00000-of-00001.parquet data/external/arena-board/text_style_control-full.parquet
fi
