#!/usr/bin/env bash
# Publishes the version in plugin.json with its notes, once.
# The notes: .github/releases/<version>.md, first line "# <title>".
set -euo pipefail
version=$(jq -er .version .claude-plugin/plugin.json)
notes=".github/releases/$version.md"
published=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=100" --jq '.[].tag_name')
if grep -qxF "v$version" <<< "$published"; then
  echo "v$version is already published."
  exit 0
fi
title=$(sed -n '1s/^# //p' "$notes")
[[ -n "$title" ]] || { echo "$notes needs '# <title>' as its first line." >&2; exit 1; }
tail -n +3 "$notes" > "$RUNNER_TEMP/notes.md"
gh release create "v$version" --repo "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" \
  --title "$title" --notes-file "$RUNNER_TEMP/notes.md"
