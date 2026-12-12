# Install Tailcat-QUIC

Install on both machines, then use `tailcat` as shown in the [quick start](README.md#quick-start). See the [latest release](https://github.com/LiuTangLei/tailcat-quic/releases/latest).

This release is based on upstream Tailcat v0.8.0. The fork revision `v0.8.0-quic.2` supersedes the earlier `v0.8.1-quic` and `v0.8.2-quic` labels. Use the explicit Go version shown below. Go can still select an older build when asked for the highest version.

## Linux and macOS

```sh
curl -fsSL https://raw.githubusercontent.com/LiuTangLei/tailcat-quic/quic-v0.7/install.sh | sh
```

The script selects your OS and architecture, checks SHA-256 and the executable version, and installs the command. Running it again updates the command and keeps your saved keys. It prefers a writable standard directory already on `PATH`, falling back to `~/.local/bin` for a regular user or `/usr/local/bin` for root. In Termux it uses `$PREFIX/bin`.

If the fallback directory is not on `PATH`, the installer prints the directory to add to your shell configuration. A custom destination or a pinned version is optional:

```sh
curl -fsSL https://raw.githubusercontent.com/LiuTangLei/tailcat-quic/quic-v0.7/install.sh -o /tmp/tailcat-install.sh
sh /tmp/tailcat-install.sh --version v0.8.0-quic.2 --bin-dir "$HOME/.local/bin"
```

## Windows

Run in PowerShell:

```powershell
irm https://raw.githubusercontent.com/LiuTangLei/tailcat-quic/quic-v0.7/install.ps1 | iex
```

It installs for the current user, verifies the download and adds the command to the user `PATH`. Open a new terminal if needed. Administrative privileges and execution-policy changes are unnecessary.

## Prebuilt packages

Download from [Releases](https://github.com/LiuTangLei/tailcat-quic/releases/latest):

| Platform | Architectures | Packages |
| --- | --- | --- |
| Linux | amd64, arm64, armv7 | tar.gz, DEB, RPM |
| macOS | Intel, Apple Silicon | tar.gz |
| Windows | amd64, arm64 | ZIP |

Archives contain the `tailcat` executable and documentation. For DEB/RPM, install the downloaded package with your usual package manager, for example `sudo apt install ./tailcat-quic_0.8.0-quic.2_amd64.deb` or `sudo dnf install ./tailcat-quic_0.8.0-quic.2_amd64.rpm`.

The DEB and RPM packages use epoch 1 so this revision upgrades both earlier labels. The epoch is package metadata. The executable reports `v0.8.0-quic.2`.

Both the official package and this fork provide a command named `tailcat`; choose which one your machines use. The packages do not start a background service.

## Homebrew

```sh
brew tap LiuTangLei/tailcat-quic https://github.com/LiuTangLei/tailcat-quic.git
brew install LiuTangLei/tailcat-quic/tailcat-quic
```

Update with `brew update && brew upgrade tailcat-quic`. If you installed one of the earlier labels, use `brew update && brew reinstall LiuTangLei/tailcat-quic/tailcat-quic` to pick up the corrected version.

## Scoop

```powershell
scoop install https://raw.githubusercontent.com/LiuTangLei/tailcat-quic/quic-v0.7/bucket/tailcat-quic.json
```

If Scoop keeps an earlier label, uninstall that package with `scoop uninstall tailcat-quic` and run the install command above again.

## Nix

```sh
nix run github:LiuTangLei/tailcat-quic/quic-v0.7
# Or install:
nix profile install github:LiuTangLei/tailcat-quic/quic-v0.7#tailcat-quic
```

## Container

```sh
docker run --rm -i ghcr.io/liutanglei/tailcat-quic:latest
```

Linux amd64 and arm64 images are available. Use `:v0.8.0-quic.2` to pin a version. Keep `-i` for stdin; omit `-t` when transferring data, because a terminal can mix status messages into the byte stream.

## Build from source

Use the Go version declared in the source's `go.mod`. Tailcat `v0.8.0-quic.2` uses Go 1.27.4.

```sh
go run github.com/LiuTangLei/tailcat-quic/install@v0.8.0-quic.2
```

This builds the pinned source and installs `tailcat` to `GOBIN` or `GOPATH/bin`. It also supports source builds on FreeBSD and OpenBSD. The small bootstrap handles this fork's dependency replacements; direct `go install …/cmd/tailcat@version` does not support them.

To build from a checkout instead:

```sh
git clone --branch v0.8.0-quic.2 --depth 1 https://github.com/LiuTangLei/tailcat-quic.git
cd tailcat-quic
go build -trimpath -tags "$(cat build-tags.txt)" -ldflags='-X main.version=v0.8.0-quic.2' -o tailcat ./cmd/tailcat
```

Android/Termux uses the CLI's Linux runtime helpers; it is not an Android VPN app. Browser/WASM is covered under [Experimental features](docs/experimental.md).
