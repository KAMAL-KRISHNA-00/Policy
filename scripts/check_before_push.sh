#!/usr/bin/env bash
set -euo pipefail

if ! git rev-parse --show-toplevel >/dev/null 2>&1; then
  echo "FAIL: run this check from inside the Git repository."
  exit 2
fi

tracked="$(git ls-files)"
unsafe_paths="$(printf '%s\n' "$tracked" | grep -E '(^|/)\.env$|^docs(/|$)|^chroma_db(/|$)' || true)"
if [[ -n "$unsafe_paths" ]]; then
  echo "FAIL: sensitive paths are tracked:"
  printf '%s\n' "$unsafe_paths"
  exit 1
fi

# Catch common provider-key assignments and recognizable token prefixes in tracked content.
if git grep --cached -n -I -E '(OPENAI_API_KEY|GEMINI_API_KEY|GROQ_API_KEY)[[:space:]]*=[[:space:]]*[^[:space:]#]{8,}|(sk-[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,})' -- ':!*.lock' >/tmp/policyclash-key-scan.txt; then
  echo "FAIL: key-like value found in tracked content:"
  cat /tmp/policyclash-key-scan.txt
  rm -f /tmp/policyclash-key-scan.txt
  exit 1
fi
rm -f /tmp/policyclash-key-scan.txt
echo "PASS: no tracked .env, docs/, chroma_db/, or key-like values found."
