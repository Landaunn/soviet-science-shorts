# Publishing a release

1. Set the same `X.Y.Z` version in [plugin.json](../plugins/soviet-science-shorts/plugin.json) and the [Codex manifest](../plugins/soviet-science-shorts/.codex-plugin/plugin.json). Commit the changes and wait for **Check** to pass on `main`.
2. From the tested commit, run `bash .github/package.sh v0.2.0` with the intended tag. This reads `HEAD` and writes the two ZIPs and `SHA256SUMS` to `dist/`. The script uses Git, Bash, jq, unzip and sha256sum.
3. When ready to publish, create and push that tag. For version 0.2.0, run `git tag v0.2.0` followed by `git push origin v0.2.0`.

**Release** runs the checks again on the tagged commit, verifies the archives and publishes both downloads with generated notes. The README badge follows the latest GitHub release. Use a new version for subsequent changes.
