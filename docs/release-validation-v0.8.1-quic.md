# v0.8.1-quic validation

The application test suite passed on the release candidate at 27e99b9286aeb850b459049e75ec9102f75a6231 with Go 1.27.4 on macOS arm64. Port mapping was disabled for local tests. Tests included admission changes, cancellation, half-close and retransmission of the final FIN.

The release uses public Go modules with GOWORK disabled. The Tailscale core is v1.104.7-tailcat.2, QUIC is v0.65.0-quic.5, and uTLS is v1.8.3-quic.2. The core retains its WireGuard v0.0.35 build dependency. Tailcat carries application traffic over authenticated H3.

The installer check compares the shell, PowerShell and Go defaults and derives the application checksum from the release commit. The package includes this document so that the archive verifier can check the release version.

See VALIDATION.md and build.json on the GitHub release for the final revision, artifact hashes, native execution, two-host measurements and limitations.
