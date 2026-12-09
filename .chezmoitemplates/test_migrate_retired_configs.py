"""Exercise the retired-config migration's ~/.config/mise cleanup, offline."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent.parent
CHEZMOI = shutil.which("chezmoi")


@unittest.skipUnless(CHEZMOI, "chezmoi is required to render the script")
class RetiredMiseCopyTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.temp / "source"
        source_mise = self.source / "dot_config/mise"
        (source_mise / "conf.d").mkdir(parents=True)
        (source_mise / "conf.d/10-dotfiles.toml").write_text("[tools]\n")
        (source_mise / "mise.lock").write_text("lockfile_version = 2\n")
        self.source_lock = source_mise / "mise.lock"

        self.home = self.temp / "home"
        self.mise_dir = self.home / ".config/mise"
        (self.mise_dir / "conf.d").mkdir(parents=True)
        (self.mise_dir / "micromamba-env.sh").write_text("# kept\n")

        config = self.temp / "chezmoi.toml"
        config.write_text("")
        data = {"chezmoi": {"sourceDir": str(self.source),
                            "destDir": str(self.home)}}
        rendered = subprocess.run(
            [CHEZMOI, "--config", str(config), "--source", str(SOURCE),
             "--destination", str(self.home),
             "--override-data", json.dumps(data), "execute-template", "--file",
             str(SOURCE / "run_before_10-migrate-retired-configs.sh.tmpl")],
            check=True, capture_output=True, text=True,
        ).stdout
        self.script = self.temp / "migrate.sh"
        self.script.write_text(rendered)

    def run_script(self):
        # A missing OMARCHY_PATH keeps the unrelated skill migration inert.
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.home),
               "OMARCHY_PATH": str(self.temp / "no-omarchy")}
        result = subprocess.run(["/bin/sh", str(self.script)],
                                capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def add_sidecar(self, tool, version):
        directory = self.mise_dir / "locks" / tool / version
        directory.mkdir(parents=True)
        (directory / "pyproject.toml").write_text("[project]\n")
        (directory / "uv.lock").write_text("version = 1\n")

    def test_removes_the_repo_copy_and_keeps_the_rest(self):
        (self.mise_dir / "mise.lock").symlink_to(self.source_lock)
        (self.mise_dir / "conf.d/10-dotfiles.toml").write_text("[tools]\nold = 1\n")
        self.add_sidecar("pipx-ty", "0.0.113")
        self.add_sidecar("pipx-ruff", "0.17.6")

        result = self.run_script()

        self.assertFalse(os.path.lexists(self.mise_dir / "mise.lock"))
        self.assertFalse((self.mise_dir / "conf.d").exists())
        self.assertFalse((self.mise_dir / "locks").exists())
        self.assertTrue((self.mise_dir / "micromamba-env.sh").is_file())
        self.assertIn("retired the ~/.config/mise copy", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_preserves_files_the_repo_did_not_put_there(self):
        other = self.temp / "other.lock"
        other.write_text("")
        (self.mise_dir / "mise.lock").symlink_to(other)
        local = self.mise_dir / "conf.d/99-local.toml"
        local.write_text("[tools]\njq = '1'\n")
        stray = self.mise_dir / "locks/notes.txt"
        stray.parent.mkdir()
        stray.write_text("mine\n")

        result = self.run_script()

        self.assertTrue((self.mise_dir / "mise.lock").is_symlink())
        self.assertTrue(local.is_file())
        self.assertTrue(stray.is_file())
        self.assertIn("preserving ~/.config/mise/conf.d/99-local.toml", result.stderr)
        self.assertIn("preserving unrecognized files under ~/.config/mise/locks",
                      result.stderr)
        self.assertNotIn("retired the ~/.config/mise copy", result.stdout)

    def test_second_run_is_quiet(self):
        (self.mise_dir / "mise.lock").symlink_to(self.source_lock)
        (self.mise_dir / "conf.d/10-dotfiles.toml").write_text("[tools]\n")
        self.run_script()

        result = self.run_script()

        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        self.assertTrue(self.source_lock.is_file())


if __name__ == "__main__":
    unittest.main()
