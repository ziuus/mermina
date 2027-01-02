"""Actual local configuration copy and rollback in disposable directories only."""
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1]
SCRIPT = SOURCE / 'install.py'
SPEC = importlib.util.spec_from_file_location('mermina_installer', SCRIPT)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class LocalCopyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / 'home'
        self.home.mkdir()
        self.config = self.tmp / 'xdg-config'
        self.env = {'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.config),
                    'PATH': os.defpath, 'LC_ALL': 'C.UTF-8', 'PYTHONNOUSERSITE': '1',
                    'PYTHONDONTWRITEBYTECODE': '1'}

    def run_cli(self, *args, env=None, expected=0):
        effective_env = env or self.env
        requested = Path(effective_env.get('XDG_CONFIG_HOME') or Path(effective_env['HOME']) / '.config')
        if any(flag in args for flag in ('--apply','--rollback')) and requested.is_absolute():
            self.assertTrue(requested.resolve().is_relative_to(self.tmp), 'write-mode test must remain inside fixture')
        result = subprocess.run([sys.executable, '-B', str(SCRIPT), *args], env=effective_env,
                                cwd=self.home, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def assert_bundle_matches(self, root):
        for src, dest, mode, signature in installer.FILES:
            p = root / dest
            self.assertEqual(p.read_bytes(), (SOURCE / src).read_bytes(), dest)
            self.assertEqual(installer.digest(p.read_bytes()), signature, dest)
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), mode, dest)
        receipt = root / installer.RECEIPT
        self.assertEqual(stat.S_IMODE(receipt.stat().st_mode), 0o600)
        info = json.loads(receipt.read_text())
        self.assertEqual(len(info['files']), len(installer.FILES))

    def test_dry_run_then_actual_install_and_rollback_preserve_unrelated_data(self):
        self.assertIn('Would copy', self.run_cli('--dry-run').stdout)
        self.assertFalse(self.config.exists())
        self.assertIn('Would copy', self.run_cli().stdout)
        self.assertFalse(self.config.exists())
        self.config.mkdir()
        unrelated = self.config / 'unrelated.txt'; unrelated.write_text('keep me')
        self.assertIn('No applications or scripts were started', self.run_cli('--apply').stdout)
        self.assert_bundle_matches(self.config)
        self.run_cli('--apply', expected=1)  # identical reinstall must not overwrite
        self.assert_bundle_matches(self.config)
        self.run_cli('--rollback')
        self.assertEqual(sorted(p.name for p in self.config.iterdir()), ['unrelated.txt'])
        self.assertEqual(unrelated.read_text(), 'keep me')
        self.run_cli('--rollback', expected=1)

    def test_collision_or_symlink_prevents_any_copy(self):
        self.config.mkdir()
        outside = self.tmp / 'outside'; outside.mkdir()
        sentinel = outside / 'style.css'; sentinel.write_text('outside original')
        wofi = self.config / 'wofi'; wofi.symlink_to(outside, target_is_directory=True)
        self.run_cli('--apply', expected=1)
        self.assertTrue(wofi.is_symlink())
        self.assertEqual(sentinel.read_text(), 'outside original')
        self.assertEqual([p.name for p in self.config.iterdir()], ['wofi'])
        wofi.unlink(); wofi.mkdir(); (wofi / 'personal').write_text('user')
        self.run_cli('--apply', expected=1)
        self.assertEqual((wofi/'personal').read_text(),'user')
        self.assertFalse((self.config/'conky').exists())
        linked_root = self.tmp/'linked-root'; linked_root.symlink_to(outside, target_is_directory=True)
        env = {**self.env, 'XDG_CONFIG_HOME': str(linked_root)}
        self.run_cli('--apply', env=env, expected=1)
        self.assertEqual(list(outside.iterdir()), [sentinel])
        env = {**self.env, 'XDG_CONFIG_HOME': str(linked_root / 'subconfig')}
        self.run_cli('--apply', env=env, expected=1)
        self.assertEqual(list(outside.iterdir()), [sentinel])

    def test_default_home_config_and_relative_xdg_rejection(self):
        env = self.env.copy(); env.pop('XDG_CONFIG_HOME')
        self.run_cli('--apply', env=env)
        self.assert_bundle_matches(self.home / '.config')
        self.run_cli('--rollback', env=env)
        self.assertTrue((self.home / '.config').is_dir())
        self.assertEqual(list((self.home / '.config').iterdir()), [])
        env['XDG_CONFIG_HOME'] = 'relative-path'
        self.run_cli('--apply', env=env, expected=1)
        self.assertFalse((self.home/'relative-path').exists())
        env['XDG_CONFIG_HOME'] = '/tmp/..'
        self.run_cli('--dry-run', env=env, expected=1)

    def test_rollback_keeps_modified_file_and_extra_user_file(self):
        self.run_cli('--apply')
        path = self.config / 'wofi/style.css'
        initial = path.read_bytes(); path.write_text('user changed')
        extra = self.config / 'conky/user-extra'; extra.write_text('user extra')
        mode_changed = self.config / 'conky/update-clock.sh'; mode_changed.chmod(0o600)
        r = self.run_cli('--rollback', expected=1)
        self.assertIn('wofi/style.css', r.stderr)
        self.assertEqual(path.read_text(), 'user changed')
        self.assertTrue((self.config/installer.RECEIPT).is_file())
        self.assertEqual(extra.read_text(), 'user extra')
        self.assertTrue(mode_changed.is_file())
        self.assertEqual(stat.S_IMODE(mode_changed.stat().st_mode),0o600)
        mode_changed.chmod(0o755)
        path.write_bytes(initial)
        self.run_cli('--rollback')
        self.assertFalse(path.exists())
        self.assertFalse((self.config/installer.RECEIPT).exists())
        self.assertEqual(extra.read_text(), 'user extra')

    def test_rollback_never_follows_replaced_symlink_or_invalid_receipt(self):
        self.run_cli('--apply')
        outside = self.tmp / 'outside.txt'; outside.write_text('outside data')
        path = self.config / 'wofi/style.css'; original = path.read_bytes()
        receipt = self.config / installer.RECEIPT; valid = receipt.read_bytes()
        bad = json.loads(valid); bad['files'][0]['path'] = '../outside.txt'; receipt.write_text(json.dumps(bad))
        self.run_cli('--rollback', expected=1)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(outside.read_text(), 'outside data')
        for key,value in [('sha256','0'*64),('mode',0o777)]:
            bad=json.loads(valid); bad['files'][0][key]=value; receipt.write_text(json.dumps(bad))
            self.run_cli('--rollback', expected=1)
            self.assertEqual(path.read_bytes(), original)
        for key,value in [('bundle','wrong-bundle'),('root',str(self.tmp/'wrong-root'))]:
            bad=json.loads(valid); bad[key]=value; receipt.write_text(json.dumps(bad))
            self.run_cli('--rollback', expected=1)
            self.assertEqual(path.read_bytes(), original)
        receipt.write_bytes(valid)
        path.unlink(); path.symlink_to(outside)
        self.run_cli('--rollback', expected=1)
        self.assertTrue(path.is_symlink())
        self.assertEqual(outside.read_text(), 'outside data')
        self.assertTrue(receipt.exists())

    def test_rollback_preserves_replaced_same_content_and_replaced_directory(self):
        self.run_cli('--apply')
        original = self.config / 'wofi/style.css'
        replacement = self.config / 'wofi/replacement.tmp'
        replacement.write_bytes(original.read_bytes()); replacement.chmod(0o644)
        old_inode = original.stat().st_ino
        os.replace(replacement, original)
        self.assertNotEqual(original.stat().st_ino, old_inode)
        # Replace an originally created directory with unrelated empty state.
        d = self.config / 'wofi-config'; held = self.config / 'moved-original'
        d.rename(held); d.mkdir()
        self.run_cli('--rollback', expected=1)
        self.assertTrue(original.is_file())
        self.assertTrue(d.is_dir())
        self.assertTrue(held.is_dir())
        self.assertTrue((self.config/installer.RECEIPT).is_file())

    def create_group_inheriting_config(self):
        # Directory setgid is ordinary group inheritance, not execution
        # privilege. The entire group-inheriting tree is our own disposable
        # fixture; no real configuration or group ownership is changed.
        self.config.mkdir()
        self.config.chmod(0o2750)
        if not self.config.stat().st_mode & stat.S_ISGID:
            self.skipTest('fixture filesystem does not support directory group inheritance')
        sentinel = self.config / 'unrelated.txt'
        sentinel.write_text('keep fictional data')
        self.run_cli('--apply')
        self.assert_bundle_matches(self.config)
        receipt = json.loads((self.config / installer.RECEIPT).read_text())
        self.assertTrue(all(entry['identity'][2] & stat.S_ISGID for entry in receipt['directories']))
        return sentinel

    def test_rollback_accepts_actual_inherited_directory_group_mode(self):
        sentinel = self.create_group_inheriting_config()
        root_mode = stat.S_IMODE(self.config.stat().st_mode)
        result = self.run_cli('--rollback')
        self.assertIn(f'Removed {len(installer.FILES)} matching installed files', result.stdout)
        self.assertEqual(list(self.config.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_text(), 'keep fictional data')
        self.assertEqual(stat.S_IMODE(self.config.stat().st_mode), root_mode)

    def test_group_inheritance_rollback_still_rejects_invalid_modes_and_retains_changes(self):
        sentinel = self.create_group_inheriting_config()
        receipt = self.config / installer.RECEIPT
        valid = receipt.read_bytes()
        protected = self.config / 'wofi/style.css'
        original = protected.read_bytes()
        for special in (stat.S_ISUID, stat.S_ISVTX):
            invalid = json.loads(valid)
            invalid['directories'][0]['identity'][2] |= special
            receipt.write_text(json.dumps(invalid))
            self.run_cli('--rollback', expected=1)
            self.assertEqual(protected.read_bytes(), original)
        invalid = json.loads(valid)
        invalid['files'][0]['identity'][2] |= stat.S_ISGID
        receipt.write_text(json.dumps(invalid))
        self.run_cli('--rollback', expected=1)
        self.assertEqual(protected.read_bytes(), original)
        receipt.write_bytes(valid)
        protected.write_text('ordinary user edit in fixture')
        result = self.run_cli('--rollback', expected=1)
        self.assertIn('wofi/style.css', result.stderr)
        self.assertEqual(protected.read_text(), 'ordinary user edit in fixture')
        self.assertTrue(receipt.exists())
        self.assertEqual(sentinel.read_text(), 'keep fictional data')
        protected.write_bytes(original)
        # Clearing directory group inheritance changes its recorded identity.
        # Even when the remaining installed file is unchanged, that directory
        # is now user-modified and must not be removed.
        changed_dir = protected.parent
        changed_dir.chmod(stat.S_IMODE(changed_dir.stat().st_mode) & ~stat.S_ISGID)
        self.run_cli('--rollback')
        self.assertTrue(changed_dir.is_dir())
        self.assertFalse(protected.exists())
        self.assertFalse(receipt.exists())
        self.assertEqual(sentinel.read_text(), 'keep fictional data')

    def test_changed_bundle_source_is_refused_before_writing(self):
        fake_source = self.tmp / 'source'; fake_source.mkdir()
        for src, _, mode, _ in installer.FILES:
            f = fake_source / src; f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes((SOURCE/src).read_bytes()); f.chmod(mode)
        (fake_source/'config/wofi/style.css').write_text('changed locally')
        with patch.object(installer,'SOURCE',fake_source):
            with self.assertRaises(ValueError):
                installer.install(self.config,dry_run=False)
        self.assertFalse(self.config.exists())

    def test_injected_copy_failure_removes_only_created_artifacts(self):
        self.config.mkdir(); sentinel = self.config / 'existing'; sentinel.write_text('untouched')
        real = installer.write_owned
        count = 0
        def fail_on_third(path, data, mode, created):
            nonlocal count
            count += 1
            if count == 3:
                raise OSError('synthetic write failure')
            return real(path, data, mode, created)
        with patch.object(installer, 'write_owned', side_effect=fail_on_third):
            with self.assertRaises(OSError):
                installer.install(self.config, dry_run=False)
        self.assertEqual(sorted(p.name for p in self.config.iterdir()), ['existing'])
        self.assertEqual(sentinel.read_text(), 'untouched')


if __name__ == '__main__':
    unittest.main()
