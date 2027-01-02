"""Actual portable package and copy/rollback through disposable fake HOME/XDG only."""

import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts/package-bundle.py"
spec = importlib.util.spec_from_file_location("mermina_packager", TOOL)
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)
FILES = dict((n, (mode, digest)) for n, mode, digest in
             packager.installer_files((ROOT / "install.py").read_bytes()))
EXTRA = {"install.py", "README.md", "LICENSE", "docs/architecture.md", "docs/architecture.svg"}


class PortableBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mermina-package-fixture-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.home = self.root / "fake-home"
        self.home.mkdir()
        self.config = self.root / "fake-xdg-config"
        self.cwd = self.root / "unrelated-cwd"
        self.cwd.mkdir()
        self.env = {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.config),
                    "TMPDIR": str(self.root), "PATH": os.defpath, "LC_ALL": "C.UTF-8",
                    "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"}

    def run_command(self, *args):
        # Strict boundary for all subprocesses, including installer write modes.
        self.assertTrue(Path(self.env["HOME"]).resolve().is_relative_to(self.root))
        self.assertTrue(Path(self.env["XDG_CONFIG_HOME"]).resolve().is_relative_to(self.root))
        self.assertEqual(Path(self.env["XDG_CONFIG_HOME"]).resolve(), self.config)
        self.assertTrue(self.cwd.resolve().is_relative_to(self.root))
        return subprocess.run([sys.executable, "-B", *map(str, args)], cwd=self.cwd,
                              env=self.env, capture_output=True, text=True, timeout=10)

    def check_archive(self, path):
        expected = set(FILES) | EXTRA
        with tarfile.open(path, "r:gz") as archive:
            members = archive.getmembers()
            self.assertEqual(len(members), len(expected) + 1)
            self.assertEqual({m.name for m in members}, {packager.PREFIX + n for n in expected | {"SHA256SUMS"}})
            seen = {}
            for member in members:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.mtime), (0, 0, 0))
                relative = member.name.removeprefix(packager.PREFIX)
                data = archive.extractfile(member).read()
                if relative != "SHA256SUMS":
                    self.assertEqual(data, (ROOT / relative).read_bytes())
                    mode = FILES[relative][0] if relative in FILES else 0o644
                    self.assertEqual(member.mode, mode)
                    seen[relative] = hashlib.sha256(data).hexdigest()
            manifest = archive.extractfile(packager.PREFIX + "SHA256SUMS").read().decode()
            self.assertEqual(dict(line.split("  ", 1)[::-1] for line in manifest.splitlines()), seen)

    def test_two_cli_archives_and_actual_extracted_install_rollback(self):
        outputs = [self.root / "first.tar.gz", self.root / "second.tar.gz"]
        for output in outputs:
            result = self.run_command(TOOL, output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(hashlib.sha256(output.read_bytes()).hexdigest(), result.stdout)
        self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())
        self.check_archive(outputs[0])

        extraction = self.root / "extracted"
        extraction.mkdir()
        with tarfile.open(outputs[0], "r:gz") as archive:
            archive.extractall(extraction, filter="data")
        source = extraction / "mermina"
        for path, (mode, _) in FILES.items():
            self.assertEqual(stat.S_IMODE((source / path).stat().st_mode), mode)
        installer = source / "install.py"
        result = self.run_command(installer, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No files changed", result.stdout)
        self.assertFalse(self.config.exists())

        self.config.mkdir()
        sentinel = self.config / "unrelated-fixture.txt"
        sentinel.write_bytes(b"keep fictional data")
        result = self.run_command(installer, "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No applications or scripts were started", result.stdout)
        receipt = self.config / ".mermina-install.json"
        data = json.loads(receipt.read_text())
        self.assertEqual(data["root"], str(self.config))
        assignments = [n.value for n in ast.parse(installer.read_text()).body
                       if isinstance(n, ast.Assign) and len(n.targets) == 1
                       and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "FILES"]
        for origin, dest, mode, digest in ast.literal_eval(assignments[0]):
            installed = self.config / dest
            self.assertTrue(installed.resolve().is_relative_to(self.config))
            self.assertEqual(installed.read_bytes(), (source / origin).read_bytes())
            self.assertEqual(stat.S_IMODE(installed.stat().st_mode), mode)
            self.assertEqual(hashlib.sha256(installed.read_bytes()).hexdigest(), digest)
        self.assertEqual(len(data["files"]), len(FILES))
        self.assertEqual(stat.S_IMODE(receipt.stat().st_mode), 0o600)
        self.assertNotEqual(self.run_command(installer, "--apply").returncode, 0)
        result = self.run_command(installer, "--rollback")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(self.config.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b"keep fictional data")

    def test_bundle_retains_architecture_documentation_without_installing(self):
        outputs = [self.root / "docs-first.tar.gz", self.root / "docs-second.tar.gz"]
        for output in outputs:
            result = self.run_command(TOOL, output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(hashlib.sha256(output.read_bytes()).hexdigest(), result.stdout)
        self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())
        self.check_archive(outputs[0])
        self.assertFalse({"docs/architecture.md", "docs/architecture.svg"} & set(FILES))
        extraction = self.root / "docs-extracted"
        extraction.mkdir()
        with tarfile.open(outputs[0], "r:gz") as archive:
            archive.extractall(extraction, filter="data")
        root = extraction / "mermina"
        readme = root / "README.md"
        architecture = root / "docs/architecture.md"
        diagram = root / "docs/architecture.svg"
        self.assertIn("(docs/architecture.md)", readme.read_text())
        self.assertIn("(architecture.svg)", architecture.read_text())
        self.assertTrue(diagram.is_file())
        self.assertTrue((root / "config").is_dir())
        self.assertTrue((root / "aesthetic").is_dir())
        self.assertTrue((root / "install.py").is_file())
        self.assertIn("https://github.com/ziuus/mermina/blob/4f2138a5c2052ed02327c504da985cd8d53a10fb/scripts/package-bundle.py", architecture.read_text())
        self.assertFalse((root / "scripts/package-bundle.py").exists())
        self.assertFalse(self.config.exists())

    def test_bundle_requires_reviewed_documentation_members(self):
        source = self.fixture_source()
        archive_bytes = packager.tar_bytes(source)
        (source / "docs/other-fixture.md").write_text("unlisted fictional note")
        self.assertEqual(packager.tar_bytes(source), archive_bytes)
        diagram = source / "docs/architecture.svg"
        diagram.chmod(0o755)
        invalid_mode = self.root / "invalid-doc-mode.tar.gz"
        with self.assertRaises(ValueError):
            packager.package(source, invalid_mode)
        self.assertFalse(invalid_mode.exists())
        diagram.chmod(0o644)
        (source / "docs/architecture.md").unlink()
        missing = self.root / "missing-doc.tar.gz"
        with self.assertRaises(OSError):
            packager.package(source, missing)
        self.assertFalse(missing.exists())

    def fixture_source(self):
        source = self.root / "reviewed-fixture"
        for name in set(FILES) | EXTRA:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        return source

    def test_bundle_rejects_changed_source_or_wrong_executable_mode(self):
        source = self.fixture_source()
        target = source / "config/wofi/style.css"
        original = target.read_bytes()
        target.write_bytes(b"fictional modified bytes")
        output = self.root / "refused.tar.gz"
        with self.assertRaises(ValueError):
            packager.package(source, output)
        self.assertFalse(output.exists())
        target.write_bytes(original)
        script = source / "config/conky/update-clock.sh"
        script.chmod(0o644)
        with self.assertRaises(ValueError):
            packager.package(source, output)
        self.assertFalse(output.exists())

    def test_bundle_excludes_unlisted_files_and_missing_required(self):
        source = self.fixture_source()
        expected = packager.tar_bytes(source)
        (source / "config/wofi/unlisted-fixture.txt").write_text("fictional extra")
        self.assertEqual(packager.tar_bytes(source), expected)
        (source / "aesthetic/conky-clocks/LICENSE").unlink()
        output = self.root / "missing.tar.gz"
        with self.assertRaises(OSError):
            packager.package(source, output)
        self.assertFalse(output.exists())

    def test_destination_no_clobber(self):
        output = self.root / "existing.tar.gz"
        output.write_bytes(b"fictional existing file")
        self.assertNotEqual(self.run_command(TOOL, output).returncode, 0)
        self.assertEqual(output.read_bytes(), b"fictional existing file")
        self.assertEqual(list(self.root.glob(".mermina-bundle-*")), [])


if __name__ == "__main__":
    unittest.main()
