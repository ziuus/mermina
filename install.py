#!/usr/bin/env python3
"""Copy the tracked Mermina configuration bundle without replacing user files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

SOURCE = Path(__file__).resolve().parent
RECEIPT = ".mermina-install.json"
# Explicit reviewed files, not arbitrary untracked files in a checkout.
BUNDLE = "63554d9e749d784f4127b989946ffa4dc607382a"
FILES = (
    ('config/wofi/config', 'wofi/config', 0o644, '0cc007d831a2083889a29c82201f4f336c2ead99928d4998b4ca4523e5afb162'),
    ('config/wofi/style.css', 'wofi/style.css', 0o644, 'f8ec2ee1223791d891f0da57aead9882258f7c750b7dfc945130b8c41a436464'),
    ('config/conky/aesthetic_glass_clock.conf', 'conky/aesthetic_glass_clock.conf', 0o644, '52b68e70996fcd38ba9fd1b22b69311626a48b11b6594a7d84b121850cbb80e7'),
    ('config/conky/clock.conf', 'conky/clock.conf', 0o644, '9b0e3fcd13b88b285c0f899a75c6e93a9277d4975f8a2228f0681bbcdac8212f'),
    ('config/conky/material_you_clock.conf', 'conky/material_you_clock.conf', 0o644, '3de73995a4fb354c2a91473fcec88321fd50d08d6e95395b7432e140867fe17d'),
    ('config/conky/modern_awesome_clock.conf', 'conky/modern_awesome_clock.conf', 0o644, 'e5cf12e792c0b37009451250caaeacd761dfbb1cc4da6cad0922add61ac5d258'),
    ('config/conky/update-clock.sh', 'conky/update-clock.sh', 0o755, '634a4d84f603c10206f06d6c051b918c2914b2503672164e6abb1ddef73a9022'),
    ('config/conky/vertical_modern_clock.conf', 'conky/vertical_modern_clock.conf', 0o644, '9b437546a3d06ad8171cc0173a38105ce839d31aa6356592af727b57790b7775'),
    ('config/conky/visualizer.lua', 'conky/visualizer.lua', 0o644, '5cc3a233f2bb0e8139c2c0e3855eac8df38913438df44d48f2f2f953fc7cfc5b'),
    ('aesthetic/conky-clocks/LICENSE', 'conky-clocks/LICENSE', 0o644, '1126322e2cc8d165adc4c792eeb195717de2bcc7b39be1ce77959d78e87ef685'),
    ('aesthetic/conky-clocks/README.md', 'conky-clocks/README.md', 0o644, 'b11ad3f7436a339cb8f9d62c9c956cc967adcce8bdd18f0a10b4e4ac3d6a9784'),
    ('aesthetic/conky-clocks/conky/aesthetic_glass_clock.conf', 'conky-clocks/conky/aesthetic_glass_clock.conf', 0o644, '56a9d59086063a6aebc8d7016cd0b18872b890ecdd0c90464f56e143e5f8652d'),
    ('aesthetic/conky-clocks/conky/material_you_clock.conf', 'conky-clocks/conky/material_you_clock.conf', 0o644, 'a336c4ed29ac3c5baca1f49f3b9ce7508b1210b9d7d529b3d1b51d5605ebd247'),
    ('aesthetic/conky-clocks/conky/modern_awesome_clock.conf', 'conky-clocks/conky/modern_awesome_clock.conf', 0o644, '1e46044b6f8d38c066aac5c892a11d32f4584030ba7755d4eebdcab736038d50'),
    ('aesthetic/conky-clocks/conky/vertical_modern_clock.conf', 'conky-clocks/conky/vertical_modern_clock.conf', 0o644, '31ab9199deff526fc6c7f35c8f13c229fb6411412cbcb2834f8d9ca023eefae4'),
    ('aesthetic/conky-clocks/scripts/get_accent.py', 'conky-clocks/scripts/get_accent.py', 0o755, '2f4c4d302067184747269ff229efe3f31eca059e487e154c72db2ce31d50145b'),
    ('aesthetic/conky-clocks/scripts/wallpaper-minimal.sh', 'conky-clocks/scripts/wallpaper-minimal.sh', 0o755, 'a20dc4914bd25be3e3be45e987a2fc6c3f28f34626cd05d4605ecde9719d123f'),
    ('aesthetic/wofi-config/README.md', 'wofi-config/README.md', 0o644, 'aefb840b28c67211828289daa4e4c82afa4f7e58f8041ede32c5370a6a0a68a5'),
    ('aesthetic/wofi-config/config', 'wofi-config/config', 0o644, '0cc007d831a2083889a29c82201f4f336c2ead99928d4998b4ca4523e5afb162'),
    ('aesthetic/wofi-config/style.css', 'wofi-config/style.css', 0o644, 'f8ec2ee1223791d891f0da57aead9882258f7c750b7dfc945130b8c41a436464'),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def config_root():
    configured = os.environ.get("XDG_CONFIG_HOME")
    root = Path(configured) if configured else Path.home() / ".config"
    if root.anchor != "/" or root == Path("/") or ".." in root.parts:
        raise ValueError("Use an absolute, non-root XDG_CONFIG_HOME without parent aliases")
    current = Path("/")
    for part in root.parts[1:]:
        current /= part
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise ValueError(f"Configuration path contains a symlink or non-directory: {current}")
    if root.resolve() != root:
        raise ValueError("Configuration aliases are not supported; use the real directory path")
    return root


def path_below(root, name):
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or any(part == ".." for part in relative.parts):
        raise ValueError("Invalid bundle path")
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Refusing symlink: {current}")
    return current


def directories():
    return sorted({parent for _, name, _, _ in FILES for parent in Path(name).parents if parent != Path('.')},
                  key=lambda path: (len(path.parts), str(path)))


def plan(root):
    result = []
    for source, name, mode, expected in FILES:
        src = path_below(SOURCE, source)
        if not src.is_file() or not stat.S_ISREG(src.lstat().st_mode):
            raise ValueError(f"Missing or nonregular bundle source: {source}")
        body = src.read_bytes()
        if digest(body) != expected:
            raise ValueError(f"Bundle source has changed: {source}; use the reviewed checkout or copy custom files manually")
        result.append((name, body, mode, expected))
    occupied = []
    for directory in {Path(name).parts[0] for _, name, _, _ in FILES} | {RECEIPT}:
        target = root / directory
        if target.exists() or target.is_symlink():
            occupied.append(str(target))
    if occupied:
        raise FileExistsError("Nothing copied; existing destinations: " + ", ".join(sorted(occupied)))
    return result


def identity(info):
    return [info.st_dev, info.st_ino, stat.S_IMODE(info.st_mode)]


def write_owned(path, data, mode, created):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as handle:
        info = os.fstat(handle.fileno())
        record = {"path": path, "identity": identity(info), "data": data, "complete": False}
        created.append(record)
        handle.write(data)
        handle.flush()
        os.fchmod(handle.fileno(), mode)
        record["identity"] = identity(os.fstat(handle.fileno()))
        record["complete"] = True
        return record["identity"]


def remove_empty(root, records):
    # Never rmdir a replacement directory, even if empty; rmdir only our own
    # original directory identity and never recurse into user-added contents.
    for entry in reversed(records):
        try:
            directory = path_below(root, entry["path"])
            info = directory.lstat()
            if stat.S_ISDIR(info.st_mode) and identity(info) == entry["identity"]:
                directory.rmdir()
        except (OSError, ValueError):
            pass


def install(root, dry_run=True):
    print(f"Configuration root: {root}")
    items = plan(root)
    if dry_run:
        for name, _, mode, _ in items:
            print(f"Would copy {root / name} ({mode:04o})")
        print("No files changed. Use --apply explicitly to copy the reviewed bundle.")
        return 0
    root.mkdir(parents=True, exist_ok=True)
    created = []
    created_dirs = []
    file_records = []
    try:
        for relative in directories():
            directory = path_below(root, relative)
            directory.mkdir(mode=0o755)
            created_dirs.append({"path": str(relative), "identity": identity(directory.lstat())})
        for name, body, mode, expected in items:
            file_id = write_owned(path_below(root, name), body, mode, created)
            file_records.append({"path": name, "sha256": expected, "mode": mode, "identity": file_id})
        receipt = {"version": 2, "bundle": BUNDLE, "root": str(root), "files": file_records,
                   "directories": created_dirs}
        write_owned(root / RECEIPT, (json.dumps(receipt, indent=2) + "\n").encode(), 0o600, created)
    except BaseException:
        for record in reversed(created):
            try:
                target = path_below(root, record["path"].relative_to(root))
                info = target.lstat()
                if not stat.S_ISREG(info.st_mode) or identity(info) != record["identity"]:
                    continue
                current = target.read_bytes()
                # Preserve changes made by an unrelated writer. A partial
                # write is removable only if it remains our expected prefix.
                if current == record["data"] or (not record["complete"] and record["data"].startswith(current)):
                    target.unlink()
            except (OSError, ValueError):
                pass
        remove_empty(root, created_dirs)
        raise
    print(f"Copied {len(items)} configuration files. No applications or scripts were started.")
    print(f"Rollback receipt: {root / RECEIPT}")
    return 0


def valid_identity(value, mode=None, *, directory=False):
    # Linux directories legitimately inherit setgid from a group-sharing
    # parent. Accept only that extra directory bit, never special file bits.
    # Removal still compares the exact recorded device, inode, and full mode.
    allowed_mode = 0o777 | (stat.S_ISGID if directory else 0)
    return (isinstance(value, list) and len(value) == 3 and all(type(n) is int and n >= 0 for n in value)
            and (value[2] & ~allowed_mode) == 0 and (mode is None or value[2] == mode))


def read_receipt(root):
    receipt = path_below(root, RECEIPT)
    if not receipt.is_file() or not stat.S_ISREG(receipt.lstat().st_mode):
        raise ValueError("No regular Mermina installation receipt; nothing removed")
    if receipt.stat().st_size > 65536 or stat.S_IMODE(receipt.stat().st_mode) != 0o600:
        raise ValueError("Invalid Mermina receipt; nothing removed")
    raw = receipt.read_bytes()
    receipt_id = identity(receipt.lstat())
    data = json.loads(raw)
    expected = {name: (mode, signature) for _, name, mode, signature in FILES}
    expected_dirs = [str(path) for path in directories()]
    if (not isinstance(data, dict) or type(data.get("version")) is not int or data.get("version") != 2
        or data.get("bundle") != BUNDLE or data.get("root") != str(root)
        or not isinstance(data.get("files"), list) or not isinstance(data.get("directories"), list)):
        raise ValueError("Invalid Mermina receipt or mismatched reviewed bundle/root; nothing removed")
    seen = set()
    for entry in data["files"]:
        if not isinstance(entry, dict):
            raise ValueError("Invalid Mermina receipt; nothing removed")
        name = entry.get("path")
        if (not isinstance(name, str) or name not in expected or name in seen
            or (entry.get("mode"), entry.get("sha256")) != expected[name]
            or not valid_identity(entry.get("identity"), expected[name][0])):
            raise ValueError("Receipt does not match reviewed bundle paths/digests/modes; nothing removed")
        seen.add(name)
    if seen != set(expected):
        raise ValueError("Incomplete Mermina receipt; nothing removed")
    dirs = data["directories"]
    if ([entry.get("path") if isinstance(entry, dict) else None for entry in dirs] != expected_dirs
        or not all(isinstance(entry, dict) and valid_identity(entry.get("identity"), directory=True) for entry in dirs)):
        raise ValueError("Invalid Mermina receipt directories; nothing removed")
    return receipt, raw, receipt_id, data["files"], dirs


def rollback(root):
    print(f"Rollback configuration root: {root}")
    receipt, raw, receipt_id, files, dirs = read_receipt(root)
    kept = []
    removed = 0
    for entry in files:
        try:
            target = path_below(root, entry["path"])
            if not target.exists():
                continue
            info = target.lstat()
            if (not stat.S_ISREG(info.st_mode) or identity(info) != entry["identity"]
                or digest(target.read_bytes()) != entry["sha256"]):
                kept.append(entry["path"])
                continue
            target.unlink()
            removed += 1
        except (OSError, ValueError):
            kept.append(entry["path"])
    remove_empty(root, dirs)
    print(f"Removed {removed} matching installed files; unrelated files were not removed.")
    if kept:
        print("Retained modified, replaced or inaccessible files: " + ", ".join(kept), file=sys.stderr)
        print("Receipt retained; inspect these files before retrying rollback.", file=sys.stderr)
        return 1
    # Do not remove a receipt changed/replaced during rollback.
    if receipt.is_symlink() or identity(receipt.lstat()) != receipt_id or receipt.read_bytes() != raw:
        raise ValueError("Receipt changed during rollback; it was retained")
    receipt.unlink()
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="show planned copies (default, no write)")
    mode.add_argument("--apply", action="store_true", help="explicitly copy reviewed bundle into the configuration root")
    mode.add_argument("--rollback", action="store_true", help="remove only unchanged exact installed files from the recorded install")
    args = parser.parse_args()
    try:
        if os.geteuid() == 0:
            raise ValueError("Run as your normal user, not root")
        root = config_root()
        return rollback(root) if args.rollback else install(root, dry_run=not args.apply)
    except (OSError, ValueError) as exc:
        print(f"Mermina: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
