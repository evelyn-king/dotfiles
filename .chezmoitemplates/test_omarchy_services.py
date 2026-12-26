"""Exercise the rendered Omarchy service hook against fake system commands.

Every command the hook inspects or runs (omarchy, tailscale, systemctl, pacman,
pgrep, chromium) is a fake reading flag files in a temporary state directory.
PATH holds only those fakes and a few coreutils, so the host's real omarchy and
chromium are unreachable: the test makes no system changes and needs no Omarchy
host.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent.parent
CHEZMOI = shutil.which("chezmoi")
HOOK = SOURCE / "run_after_zz-omarchy-services.sh.tmpl"
USER = "tester"
EXTENSION_DIR = "/usr/share/chromium/extensions"
EXTENSION = "aeblfdkhhhdcdjpifhhbdiojplfjncoa.json"
# Real commands the hook and the fakes need besides bash builtins.
COREUTILS = ("cat", "grep", "id", "jq", "rm", "touch")

FAKES = {
    "omarchy": """#!/bin/bash
case "$1 $2" in
  "plugin list")
    enabled() { [ -e "$STATE/plugin-$1" ] && echo true || echo false; }
    printf '[{"id":"omarchy.tailscale","enabled":%s},{"id":"omarchy.dropbox","enabled":%s}]\\n' \\
      "$(enabled omarchy.tailscale)" "$(enabled omarchy.dropbox)"
    ;;
  "install service")
    drop_packages() {
      [ -e "$STATE/pkgs-missing" ] || return 0
      for package in "$@"; do
        grep -vx "$package" "$STATE/pkgs-missing" > "$STATE/pkgs-left" || true
        cat "$STATE/pkgs-left" > "$STATE/pkgs-missing"
      done
    }
    echo "$3" >> "$CALL_LOG"
    [ -z "${FAIL_INSTALL:-}" ] || exit 1
    [ -z "${PARTIAL_INSTALL:-}" ] || exit 0
    case "$3" in
      tailscale)
        touch "$STATE/ts-enabled" "$STATE/ts-receive" "$STATE/plugin-omarchy.tailscale"
        echo Running > "$STATE/ts-state"
        echo "$USER" > "$STATE/ts-operator"
        ;;
      # Dropbox starts in the background, so the fake leaves it not running.
      dropbox)
        drop_packages dropbox dropbox-cli libappindicator python-gpgme
        touch "$STATE/plugin-omarchy.dropbox"
        ;;
      1password)
        drop_packages 1password 1password-cli
        if [ -x "${0%/*}/chromium" ]; then touch "$EXTENSION_DIR/$EXTENSION"; fi
        ;;
    esac
    ;;
  "default dictation") cat "$STATE/dictation" 2>/dev/null ;;
  "install dictation")
    echo dictation >> "$CALL_LOG"
    [ -z "${FAIL_INSTALL:-}" ] || exit 1
    [ -z "${PARTIAL_INSTALL:-}" ] || exit 0
    [ "$3 $4" = "superwhisper --background" ] || exit 99
    grep -vx superwhisper-bin "$STATE/pkgs-missing" > "$STATE/pkgs-left" 2>/dev/null || true
    cat "$STATE/pkgs-left" > "$STATE/pkgs-missing" 2>/dev/null || true
    echo superwhisper > "$STATE/dictation"
    ;;
  "install hermes")
    case "$3 $4" in
      "cli --check") [ -e "$STATE/hermes-ready" ]; exit ;;
      "cli --now") ;;
      *) exit 99 ;;
    esac
    echo hermes >> "$CALL_LOG"
    [ -z "${FAIL_INSTALL:-}" ] || exit 1
    [ -z "${PARTIAL_INSTALL:-}" ] || exit 0
    touch "$STATE/hermes-ready"
    ;;
  "remove dictation")
    echo remove-dictation >> "$CALL_LOG"
    [ "$3" = voxtype ] || exit 99
    rm -f "$STATE/voxtype-installed"
    ;;
  *) echo "unexpected omarchy call: $*" >&2; exit 99 ;;
esac
""",
    "tailscale": """#!/bin/bash
case "$1" in
  status) printf '{"BackendState": "%s"}\\n' "$(cat "$STATE/ts-state" 2>/dev/null || echo NoState)" ;;
  debug) printf '{"OperatorUser": "%s"}\\n' "$(cat "$STATE/ts-operator" 2>/dev/null)" ;;
  *) exit 99 ;;
esac
""",
    "systemctl": """#!/bin/bash
case " $* " in
  *" --user "*omarchy-tailscale-receive.service*) [ -e "$STATE/ts-receive" ] ;;
  *" tailscaled.service "*) [ -e "$STATE/ts-enabled" ] ;;
  *) exit 1 ;;
esac
""",
    "pacman": """#!/bin/bash
if [ "$1 $2" = "-Qq voxtype-bin" ]; then [ -e "$STATE/voxtype-installed" ]; exit; fi
[ "$1" = -T ] || exit 99
shift
status=0
for package in "$@"; do
  if grep -qx "$package" "$STATE/pkgs-missing" 2>/dev/null; then
    echo "$package"
    status=127
  fi
done
exit $status
""",
    "pgrep": """#!/bin/bash
[ "$*" = "-x dropbox" ] && [ -e "$STATE/dropbox-running" ]
""",
}


def render(data):
    with tempfile.TemporaryDirectory() as directory:
        config = Path(directory) / "chezmoi.toml"
        config.write_text("")
        return subprocess.run(
            [CHEZMOI, "--config", str(config), "--source", str(SOURCE),
             "--override-data", json.dumps(data), "execute-template",
             "--file", str(HOOK)],
            check=True, capture_output=True, text=True,
        ).stdout


@unittest.skipUnless(CHEZMOI, "chezmoi is required to render the hook")
class OmarchyServicesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rendered = render({"chezmoi": {"os": "linux",
                                           "osRelease": {"id": "omarchy"}}})

    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.bin = self.temp / "bin"
        self.bin.mkdir()
        for name, body in FAKES.items():
            path = self.bin / name
            path.write_text(body)
            path.chmod(0o755)
        for name in COREUTILS:
            real = shutil.which(name)
            self.assertIsNotNone(real, f"{name} is required")
            (self.bin / name).symlink_to(real)
        self.state = self.temp / "state"
        self.state.mkdir()
        self.extensions = self.temp / "extensions"
        self.extensions.mkdir()
        self.log = self.temp / "calls"
        self.hook = self.temp / "hook.sh"
        self.assertIn(EXTENSION_DIR, self.rendered)
        self.hook.write_text(
            self.rendered.replace(EXTENSION_DIR, str(self.extensions)))
        self.complete()

    def complete(self):
        """Put every service in its fully configured state, with Chromium."""
        for flag in ("ts-enabled", "ts-receive", "plugin-omarchy.tailscale",
                     "plugin-omarchy.dropbox", "dropbox-running",
                     "hermes-ready"):
            (self.state / flag).touch()
        (self.state / "dictation").write_text("superwhisper\n")
        (self.state / "voxtype-installed").unlink(missing_ok=True)
        (self.state / "ts-state").write_text("Running\n")
        (self.state / "ts-operator").write_text(f"{USER}\n")
        (self.state / "pkgs-missing").unlink(missing_ok=True)
        (self.extensions / EXTENSION).touch()
        self.chromium(True)

    def chromium(self, present):
        path = self.bin / "chromium"
        path.unlink(missing_ok=True)
        if present:
            path.write_text("#!/bin/bash\nexit 99\n")
            path.chmod(0o755)

    def run_hook(self, *, tty=True, wayland=True, hook=None, **extra_env):
        env = {"PATH": str(self.bin), "HOME": str(self.temp),
               "USER": USER, "STATE": str(self.state),
               "EXTENSION_DIR": str(self.extensions), "EXTENSION": EXTENSION,
               "CALL_LOG": str(self.log), **extra_env}
        if wayland:
            env["WAYLAND_DISPLAY"] = "wayland-1"
        if tty:
            primary, secondary = os.openpty()
            self.addCleanup(os.close, primary)
            stdin = secondary
        else:
            stdin = subprocess.DEVNULL
        try:
            result = subprocess.run(
                ["/bin/bash", str(hook or self.hook)], stdin=stdin,
                capture_output=True, text=True, env=env, timeout=30,
            )
        finally:
            if tty:
                os.close(secondary)
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        return result, calls

    def test_other_hosts_do_nothing(self):
        hook = self.temp / "darwin.sh"
        hook.write_text(render({"chezmoi": {"os": "darwin"}}))
        (self.state / "ts-enabled").unlink()
        result, calls = self.run_hook(hook=hook)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(calls, [])

    def test_configured_host_does_nothing(self):
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(calls, [])

    def test_stopped_tailnet_is_a_choice_not_a_gap(self):
        (self.state / "ts-state").write_text("Stopped\n")
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_each_tailscale_gap_runs_only_the_tailscale_installer(self):
        gaps = {
            "tailscaled.service is not enabled":
                lambda: (self.state / "ts-enabled").unlink(),
            "not logged in":
                lambda: (self.state / "ts-state").write_text("NeedsLogin\n"),
            "not the Tailscale operator":
                lambda: (self.state / "ts-operator").write_text("someone\n"),
            "Taildrop receive is not enabled":
                lambda: (self.state / "ts-receive").unlink(),
            "Tailscale bar plugin":
                lambda: (self.state / "plugin-omarchy.tailscale").unlink(),
        }
        for message, breaks in gaps.items():
            with self.subTest(message):
                self.complete()
                self.log.unlink(missing_ok=True)
                breaks()
                result, calls = self.run_hook()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertEqual(calls, ["tailscale"])

    def test_each_dropbox_gap_runs_only_the_dropbox_installer(self):
        gaps = {
            "missing packages: libappindicator python-gpgme":
                lambda: (self.state / "pkgs-missing").write_text(
                    "libappindicator\npython-gpgme\n"),
            "Dropbox bar plugin":
                lambda: (self.state / "plugin-omarchy.dropbox").unlink(),
            "Dropbox is not running":
                lambda: (self.state / "dropbox-running").unlink(),
        }
        for message, breaks in gaps.items():
            with self.subTest(message):
                self.complete()
                self.log.unlink(missing_ok=True)
                breaks()
                result, calls = self.run_hook()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertEqual(calls, ["dropbox"])

    def test_each_1password_gap_runs_only_the_1password_installer(self):
        gaps = {
            "missing packages: 1password-cli":
                lambda: (self.state / "pkgs-missing").write_text(
                    "1password-cli\n"),
            "1Password Chromium extension policy is missing":
                lambda: (self.extensions / EXTENSION).unlink(),
        }
        for message, breaks in gaps.items():
            with self.subTest(message):
                self.complete()
                self.log.unlink(missing_ok=True)
                breaks()
                result, calls = self.run_hook()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertEqual(calls, ["1password"])

    def test_each_dictation_gap_switches_to_superwhisper(self):
        gaps = {
            "missing packages: superwhisper-bin":
                lambda: (self.state / "pkgs-missing").write_text(
                    "superwhisper-bin\n"),
            "the dictation backend is voxtype, not superwhisper":
                lambda: (self.state / "dictation").write_text("voxtype\n"),
            "the dictation backend is unset":
                lambda: (self.state / "dictation").unlink(),
            "Voxtype is installed":
                lambda: (self.state / "voxtype-installed").touch(),
        }
        for message, breaks in gaps.items():
            with self.subTest(message):
                self.complete()
                self.log.unlink(missing_ok=True)
                breaks()
                result, calls = self.run_hook()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(message, result.stderr)
                expected = ["dictation"]
                if message == "Voxtype is installed":
                    expected.append("remove-dictation")
                self.assertEqual(calls, expected)

    def test_unready_hermes_runs_only_the_hermes_installer(self):
        (self.state / "hermes-ready").unlink()
        result, calls = self.run_hook(tty=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("omarchy install hermes cli --now", result.stderr)
        self.assertEqual(calls, [])
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, ["hermes"])

    def test_voxtype_is_removed_after_the_switch(self):
        (self.state / "dictation").write_text("voxtype\n")
        (self.state / "voxtype-installed").touch()
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, ["dictation", "remove-dictation"])

    def test_nautilus_dropbox_is_not_required(self):
        # Omarchy 4.6's installer no longer installs it, so a host without it
        # is complete and the installer must not run.
        (self.state / "pkgs-missing").write_text("nautilus-dropbox\n")
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_extension_policy_is_not_needed_without_chromium(self):
        (self.extensions / EXTENSION).unlink()
        self.chromium(False)
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_fresh_host_runs_every_installer_in_order(self):
        for flag in self.state.iterdir():
            flag.unlink()
        (self.extensions / EXTENSION).unlink()
        (self.state / "pkgs-missing").write_text(
            "dropbox\n1password\n1password-cli\nsuperwhisper-bin\n")
        result, calls = self.run_hook()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls,
                         ["tailscale", "dropbox", "1password", "dictation",
                          "hermes"])
        self.assertTrue((self.extensions / EXTENSION).exists())

    def test_non_interactive_apply_reports_without_installing(self):
        (self.state / "ts-enabled").unlink()
        (self.state / "dropbox-running").unlink()
        (self.extensions / EXTENSION).unlink()
        for kwargs in ({"tty": False}, {"wayland": False}):
            with self.subTest(**kwargs):
                result, calls = self.run_hook(**kwargs)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, [])
                self.assertIn("omarchy install service tailscale", result.stderr)
                self.assertIn("omarchy install service dropbox", result.stderr)
                self.assertIn("omarchy install service 1password", result.stderr)

    def test_failed_installer_fails_the_hook_but_runs_the_others(self):
        (self.state / "ts-enabled").unlink()
        (self.state / "dropbox-running").unlink()
        (self.extensions / EXTENSION).unlink()
        result, calls = self.run_hook(FAIL_INSTALL="1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(calls, ["tailscale", "dropbox", "1password"])
        self.assertIn("omarchy install service tailscale failed", result.stderr)

    def test_installer_that_exits_zero_without_finishing_fails_the_hook(self):
        (self.state / "ts-operator").unlink()
        result, calls = self.run_hook(PARTIAL_INSTALL="1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(calls, ["tailscale"])
        self.assertIn("still incomplete after the installer", result.stderr)


if __name__ == "__main__":
    unittest.main()
