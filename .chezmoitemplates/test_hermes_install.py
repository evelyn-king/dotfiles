"""Exercise the rendered Ubuntu Hermes hook against a fake installer, offline."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent.parent
CHEZMOI = shutil.which("chezmoi")
COMMIT = "0123456789abcdef"

# SHELL_PATH_SETUP_RE from upstream's scripts/install.sh. A startup file with a
# matching line is left alone; any other gets a PATH line appended.
PATH_SETUP = re.compile(r"^\s*([^#\s].*)?PATH=.*\.local/bin", re.MULTILINE)

FAKE_CURL = """#!/bin/bash
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out=$2; shift ;;
    https://*) echo "curl $1" >> "$CALL_LOG" ;;
  esac
  shift
done
cp "$INSTALLER" "$out"
"""
FAKE_SHA256SUM = """#!/bin/bash
[ "$1" = -- ] && shift
exec shasum -a 256 "$1"
"""
FAKE_INSTALLER = """#!/bin/bash
echo "install $*" >> "$CALL_LOG"
[ -z "${FAIL_INSTALL:-}" ] || exit 1
runtime="${HERMES_HOME:-$HOME/.hermes}/hermes-agent"
mkdir -p "$runtime/.hermes/bin"
touch "$runtime/.hermes/bin/hermes" "$runtime/.hermes-bootstrap-complete"
chmod +x "$runtime/.hermes/bin/hermes"
"""


@unittest.skipUnless(CHEZMOI, "chezmoi is required to render the hook")
class HermesInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home = self.temp / "home"
        self.home.mkdir()
        self.log = self.temp / "calls"
        self.installer = self.temp / "installer"
        self.installer.write_text(FAKE_INSTALLER)
        self.sha256 = hashlib.sha256(self.installer.read_bytes()).hexdigest()
        self.bin = self.temp / "bin"
        self.bin.mkdir()
        fakes = {"curl": FAKE_CURL}
        if not shutil.which("sha256sum", path="/usr/bin:/bin"):
            fakes["sha256sum"] = FAKE_SHA256SUM
        for name, body in fakes.items():
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)

    def render(self, template, *, distro="ubuntu", sha256=None):
        config = self.temp / "chezmoi.toml"
        config.write_text("")
        data = {
            "chezmoi": {"os": "linux", "arch": "amd64",
                        "osRelease": {"id": distro, "versionID": "26.04"}},
            "hermes": {"installer": {"commit": COMMIT,
                                     "sha256": sha256 or self.sha256}},
        }
        return subprocess.run(
            [CHEZMOI, "--config", str(config), "--source", str(SOURCE),
             "--override-data", json.dumps(data), "execute-template", "--file",
             str(SOURCE / template)],
            check=True, capture_output=True, text=True,
        ).stdout

    def run_hook(self, *, distro="ubuntu", sha256=None, **extra_env):
        hook = self.temp / "hook.sh"
        hook.write_text(self.render("run_after_zz-install-hermes.sh.tmpl",
                                    distro=distro, sha256=sha256))
        self.log.unlink(missing_ok=True)
        result = subprocess.run(
            ["/bin/bash", str(hook)], capture_output=True, text=True,
            env={"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.home),
                 "CALL_LOG": str(self.log), "INSTALLER": str(self.installer),
                 **extra_env},
        )
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        return result, calls

    def test_fresh_host_installs_once(self):
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [
            "curl https://raw.githubusercontent.com/NousResearch/hermes-agent/"
            f"{COMMIT}/scripts/install.sh",
            "install --non-interactive --skip-browser --skip-computer-use",
        ])
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_interrupted_install_is_retried(self):
        self.run_hook()
        (self.home / ".hermes/hermes-agent/.hermes-bootstrap-complete").unlink()
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 2)

    def test_failed_install_fails_the_hook(self):
        result, _ = self.run_hook(FAIL_INSTALL="1")
        self.assertNotEqual(result.returncode, 0)

    def test_checksum_mismatch_runs_nothing(self):
        result, calls = self.run_hook(sha256="0" * 64)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checksum mismatch", result.stderr)
        self.assertEqual(len(calls), 1)
        self.assertFalse((self.home / ".hermes").exists())

    def test_other_distributions_do_nothing(self):
        result, calls = self.run_hook(distro="debian")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_startup_files_satisfy_the_installers_path_check(self):
        for name in ("dot_zshrc.tmpl", "dot_zprofile", "dot_bashrc.tmpl",
                     "dot_profile.tmpl", "dot_bash_profile"):
            with self.subTest(name):
                self.assertRegex(self.render(name), PATH_SETUP)


if __name__ == "__main__":
    unittest.main()
