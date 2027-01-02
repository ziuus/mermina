#!/usr/bin/env python3
"""Build the reviewed Mermina copy bundle as a deterministic local tar.gz."""

import argparse
import ast
import gzip
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "mermina/"


def checked_source(root, name, expected_mode):
    rel = PurePosixPath(name)
    if rel.is_absolute() or not rel.parts or ".." in rel.parts or str(rel) != name:
        raise ValueError("Invalid reviewed source path")
    path = root.joinpath(*rel.parts)
    if path.is_symlink() or any(p.is_symlink() for p in path.parents if p.is_relative_to(root)):
        raise ValueError(f"Linked source refused: {name}")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != expected_mode:
        raise ValueError(f"Unexpected regular-file mode: {name}")
    return path.read_bytes()


def installer_files(installer_source):
    # Parse the exact static allowlist; do not import/run the installer.
    module = ast.parse(installer_source.decode("utf-8"))
    assignments = [node.value for node in module.body
                   if isinstance(node, ast.Assign) and len(node.targets) == 1
                   and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "FILES"]
    if len(assignments) != 1:
        raise ValueError("Expected one static installer FILES allowlist")
    rows = ast.literal_eval(assignments[0])
    if not isinstance(rows, tuple) or not rows:
        raise ValueError("Invalid installer FILES allowlist")
    seen = set()
    for row in rows:
        if not isinstance(row, tuple) or len(row) != 4:
            raise ValueError("Invalid installer FILES entry")
        source, dest, mode, digest = row
        if (not isinstance(source, str) or not source.startswith(("config/", "aesthetic/"))
                or source in seen or not isinstance(dest, str)
                or mode not in (0o644, 0o755) or not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Unexpected installer bundle entry")
        seen.add(source)
        yield source, mode, digest


def tar_bytes(root):
    root = root.resolve(strict=True)
    files = {name: (checked_source(root, name, 0o644), 0o644)
             for name in ("install.py", "README.md", "LICENSE",
                          "docs/architecture.md", "docs/architecture.svg")}
    for name, mode, digest in installer_files(files["install.py"][0]):
        data = checked_source(root, name, mode)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Reviewed installer source digest mismatch: {name}")
        files[name] = (data, mode)
    files["SHA256SUMS"] = (
        "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                for name, (data, _) in sorted(files.items())).encode("ascii"),
        0o644,
    )
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", filename="", mtime=0, compresslevel=9) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for name, (data, mode) in sorted(files.items()):
                info = tarfile.TarInfo(PREFIX + name)
                info.size = len(data)
                info.mode = mode
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ""
                archive.addfile(info, io.BytesIO(data))
    return out.getvalue()


def package(root, output):
    output = output.absolute()
    if not output.name.endswith(".tar.gz"):
        raise ValueError("Choose a new .tar.gz file")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    if not output.parent.is_dir():
        raise FileNotFoundError("Output parent must exist")
    data = tar_bytes(root)
    # Publish a complete file atomically without replacing an existing path.
    with tempfile.TemporaryDirectory(prefix=".mermina-bundle-", dir=output.parent) as tmp:
        staged = Path(tmp) / "bundle.tar.gz"
        staged.write_bytes(data)
        os.link(staged, output)
    return hashlib.sha256(data).hexdigest(), len(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New .tar.gz file (existing parent required)")
    args = parser.parse_args()
    try:
        digest, size = package(ROOT, args.output)
    except (OSError, ValueError, SyntaxError) as exc:
        parser.exit(1, f"Bundle packaging failed: {exc}\n")
    print(f"{digest}  {args.output.name} ({size} bytes; configuration source only)")


if __name__ == "__main__":
    main()
