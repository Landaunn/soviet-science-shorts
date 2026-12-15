#!/usr/bin/env bash
# Run from the repository root. Both archives come from the same commit.
set -euo pipefail

plugin=plugins/soviet-science-shorts
skill="$plugin/skills/soviet-science-shorts"
marketplace=.agents/plugins/marketplace.json
version=$(git show "HEAD:$plugin/plugin.json" | jq -er '.version | strings')
legacy=$(git show "HEAD:$plugin/.codex-plugin/plugin.json" | jq -er '.version | strings')
number='(0|[1-9][0-9]*)'

if [[ ! $version =~ ^$number\.$number\.$number$ || $version != "$legacy" ]]; then
  echo "Expected matching X.Y.Z versions in both plugin manifests. Found '$version' and '$legacy'." >&2
  exit 1
fi
if [[ -n ${1:-} && $1 != "v$version" ]]; then
  echo "Tag '$1' does not match the plugin version. Expected v$version." >&2
  exit 1
fi

codex_zip="retrogradnauchfilm-codex-$version.zip"
skill_zip="soviet-science-shorts-skill-$version.zip"
mkdir -p dist
git archive --format=zip -9 --prefix=retrogradnauchfilm/ -o "dist/$codex_zip" HEAD "$marketplace" "$plugin"
git archive --format=zip -9 --prefix=soviet-science-shorts/ -o "dist/$skill_zip" "HEAD:$skill"

cd dist
unzip -tq "$codex_zip"
unzip -tq "$skill_zip"
sha256sum "$codex_zip" "$skill_zip" > SHA256SUMS
