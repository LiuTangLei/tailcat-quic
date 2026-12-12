# Release procedure

## Source and dependencies

Use a clean checkout of the release commit with public immutable module pins and `GOWORK=off`. Keep the numeric version of the latest merged upstream Tailcat release. Tag the first build as `vX.Y.Z-quic` and subsequent fork revisions as `vX.Y.Z-quic.N` with increasing positive integers. A fork fix never increments the upstream patch number. Preserve historical tags.

Fetch the upstream release tags and check the merged base before packaging. The package script checks the highest merged plain release tag numerically. Run `python3 scripts/test-release-version.py` to exercise the rule. Preserve package epoch 1 for DEB and RPM so upgrades from the historical v0.8.1-quic and v0.8.2-quic labels sort correctly. Confirm both formats in the final packages. Keep the Go bootstrap instructions pinned to the exact fork revision because Go version ordering can prefer those historical tags. Record the exact source revision, dependency revisions, toolchain, test scope and artifact hashes.

Keep maintenance policy here and in `AGENTS.md`, rather than in the user quick start. The shared `quic-go` repository remains automation-free. This public application repository may use bounded, manually dispatched package/container jobs on standard GitHub-hosted runners; do not add heavier per-commit automation, larger/GPU runners or long-lived caches/artifacts.

## Pin installers before packaging

Work on the release branch until the assets are public. Set the new version in `install.sh`, `install.ps1` and `install/main.go`. Commit the application changes, including the shell and PowerShell defaults. Set `TAG` to the planned application version and calculate its checksum from this Git snapshot.

```sh
export GOWORK=off
go run -mod=readonly scripts/check-installers.go -version "$TAG" -print-sum
```

Copy the printed `h1:` into `sourceSum` in `install/main.go` and commit that change. The Go module archive excludes the nested module under `install/go.mod`, so this commit leaves the application checksum unchanged. Recompute it if any application source changes. Both release packaging and asset verification check the three installer defaults and the exact pinned source checksum against the build commit. Run `sh scripts/test-installers.sh` for the offline regression check.

## Validate and package

Run relevant ordinary, race and vet checks. Runtime changes require local application tests and real-host tests in both directions, including integrity, final-byte/FIN delivery, explicit abort, direct and relay paths. Browser changes need real-browser validation. Preserve failures and slower samples. A cross-build is not native execution, and cloud packaging does not replace WAN validation.

Use the final commit ID and the planned tag.

```sh
export GOWORK=off
go mod verify
go test -count=1 -timeout=5m ./...
go test -race -p=1 -parallel=1 -count=1 -timeout=5m ./...
go vet ./...
python3 scripts/local-package.py --version "$TAG" \
  --output /absolute/path/outside/checkout/release --linux-packages
python3 scripts/verify-release-assets.py --tag "$TAG" \
  --assets /absolute/path/outside/checkout/release --revision FULL_COMMIT_ID
```

The package script produces seven executable archives and six Linux packages. `build.json` records source/toolchain/modules/hashes; `checksums.txt` covers the distributable packages. Test-only builds are never release assets. Verify documentation and binary identity inside the packages, and exercise actual native executables on available systems.

## Publish

After publication is authorized and validation is complete:

1. Push the reviewed release branch and tag the exact build commit. Run the asset verifier again with `--published` to compare the tag and public Go module checksum with the pinned source. Stop on any mismatch.
2. Create a draft release with the 13 packages, checksums, sanitized build metadata and validation record.
3. Download the uploaded assets, compare every hash and verify extracted executables before publishing the release as Latest.
4. Update `packaging/release.json` and Scoop metadata with the exact published hashes and promote the release branch to the default branch. Homebrew and Nix consume `packaging/release.json`.
5. Create `install/$TAG` at the reviewed installer commit and check the documented Go bootstrap. Run the verifier with `--revision FULL_COMMIT_ID --stable DEFAULT_BRANCH_REVISION` to compare both installer tags and the default branch with the public application checksum and the packaged binary.
6. Dispatch the bounded container job with the explicit verified release version and check both image platforms and native execution.
7. Read back the public release, default-branch install metadata and at least the available native install paths. Do not rewrite tags or replace published assets with different bytes.

Only switch stable installer metadata after the corresponding assets are public. Subsequent metadata-only commits do not change the source identity recorded for the already built release.
