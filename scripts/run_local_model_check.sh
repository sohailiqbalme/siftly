#!/bin/sh
# Run one question against the configured local LLM (config/llm.yaml)
# and save the result under docs/05-quality/. The question is sent
# with no company evidence; the reply must pass the same claim
# verifier as Gemini/Groq drafts. See docs/07-delivery/local-model-setup.md.
#
# Usage: scripts/run_local_model_check.sh <question-file>
set -eu

if [ "$#" -ne 1 ]; then
    echo "usage: $0 <question-file>" >&2
    exit 1
fi

case "$1" in
    /*) question_file="$1" ;;
    *) question_file="$(pwd)/$1" ;;
esac

if [ ! -f "$question_file" ]; then
    echo "question file not found: $1" >&2
    exit 1
fi

repo_root="$(cd "$(dirname "$0")/.." && pwd)"

if [ -x "$HOME/.local/bin/uv" ]; then
    uv_bin="$HOME/.local/bin/uv"
else
    uv_bin="uv"
fi

cd "$repo_root/backend"
exec "$uv_bin" run python scripts/local_model_check.py "$question_file"
