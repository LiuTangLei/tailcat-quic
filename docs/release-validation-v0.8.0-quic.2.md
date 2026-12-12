# v0.8.0-quic.2 validation

The upstream release is v0.8.0. This fork revision includes the changes from the two earlier labels. DEB and RPM carry epoch 1 to preserve upgrade ordering. For the Go installer, use `go run github.com/LiuTangLei/tailcat-quic/install@v0.8.0-quic.2`.

This release uses Go 1.27.4 with GOWORK disabled. Its public modules include Tailscale v1.104.7-tailcat.3, QUIC v0.65.0-quic.6 and uTLS v1.8.3-quic.2. WireGuard v0.0.35 remains a build dependency. Both peers use authenticated H3.

The release checks cover the application suite, race detection, installer versions and the Go bootstrap checksum. Package verification compares the executables with the build manifest. Two-host tests exercise direct UDP and forced DERP transfers in both directions, including final-byte delivery, half-close and recovery after a reset.

See VALIDATION.md and build.json on the GitHub release for the exact revisions, measured results, test limits and package hashes.
