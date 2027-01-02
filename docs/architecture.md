# Mermina architecture

Source reviewed at [`4f2138a`](https://github.com/ziuus/mermina/tree/4f2138a5c2052ed02327c504da985cd8d53a10fb). Mermina is a portable, copy-only configuration bundle, not a desktop installer or supervisor.

![Mermina portable bundle, installer preflight, receipt and rollback boundaries](architecture.svg)

| Component | Boundary |
| --- | --- |
| [Configuration source](../config/) and [aesthetic extras](../aesthetic/) | Reviewed static Wofi and Conky configuration, optional clock/wallpaper scripts, and original license notices. |
| [Portable packager source](https://github.com/ziuus/mermina/blob/4f2138a5c2052ed02327c504da985cd8d53a10fb/scripts/package-bundle.py) | Reads the installer's fixed source allowlist, verifies SHA-256 and source modes, retains the licenses, and creates a deterministic new archive with an internal checksum manifest. It does not install or run anything. |
| [Copy installer](../install.py) | Resolves a normal user's configuration root, refuses aliases and occupied bundle destinations, verifies reviewed content, and defaults to a no-write plan. Explicit apply copies 20 files to four bundle directories using the declared modes and writes a mode-0600 receipt. |
| Rollback in the same installer | Validates the receipt's bundle identity, root, fixed paths, hashes and recorded device/inode/mode. Removes only matching unchanged original files and matching empty original directories. Modified or replaced files are retained; the original root and unrelated contents are preserved. |

The receipt records the exact installed identity, including inherited group-sharing directory mode bits. It is not a backup of a pre-existing configuration: the installer refuses occupied destinations instead of overwriting them. Failed-copy cleanup is best effort; concurrent changes are not supported. The same reviewed source is needed for rollback. Internal checksums alone are not a signature or proof of the archive's origin.

## Verification and limits

The [portable bundle gate](https://github.com/ziuus/mermina/pull/3) verified deterministic archives and extracted install/rollback. The [directory-mode fix](https://github.com/ziuus/mermina/pull/4) verified 10 isolated installer regressions. A subsequent local artifact built from the exact source above was 14,772 bytes; independent checks verified its 23 source checksums, both MIT notices and all 20 extracted installer payloads. Five extracted CLI checks (help, no-write preview, apply, duplicate refusal, rollback) passed in a fictional normal-user configuration root with inherited setgid directories. This is evidence for that source snapshot, not a published release.

No actual Wofi, Conky, Hyprland session, optional script or existing user configuration was exercised. Apps and their dependencies must already be available, and native appearance and interaction remain unverified. A later documentation change can alter the archive bytes without changing the installer.
