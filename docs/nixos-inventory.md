# NixOS migration inventory

Initial inspection: 2026-12-14. Target: NixOS with Hyprland on both hosts,
sharing NixOS and Home Manager modules alongside the existing chezmoi tree.
This document records migration requirements, not a verified NixOS package
catalog or an installation procedure.

## Evidence and limits

- Inspected the repository, installed Omarchy defaults, and selected local
  configuration files on `gimli`. Installed or configured does not prove use.
- `maxwell` hardware and OS are user-confirmed. Its current files, peripherals,
  service state and disk layout have not been inspected remotely.
- The user service bus was inaccessible in this execution environment.
  `omarchy plugin list --json` reported that the shell was not running; this
  does not establish the actual desktop state. Bar entries below are configured
  entries, not runtime-confirmed plugins.
- No authentication files, dictation history or private keys were collected.
  No desktop configuration, packages or services were changed.
- Nix package availability, exact module options and hardware support remain
  to be checked against the selected flake inputs.

## Hosts

| Host | Evidence | Requirements to carry forward |
| --- | --- | --- |
| `gimli` | Local inspection: Omarchy, Ryzen 9 9900X, RTX 5080, integrated Radeon 610M, Realtek RTL8922AE Wi-Fi | NVIDIA/display selection, Wi-Fi, accelerated rendering, desktop monitor setup |
| `maxwell` | User-confirmed: Framework 13 Pro, Intel Core Ultra X7 358H, Omarchy | Exact Intel platform support, firmware, suspend/resume, battery controls, docking, touchpad and fingerprint verification |

The repository seeds `gimli` with an LG display at 5120x2160 at 120 Hz on
`DP-3`, scale 1.6667. The current local `monitors.lua` instead specifies scale
1.6. Omarchy also has saved monitor state that can influence the result.
Capture effective monitor settings from the desktop session before porting.

The `maxwell` template names an internal panel and a 3440x1440 at 100 Hz
external display. Treat that as a historical seed until checked on the laptop.
Do not infer its current panel or connector names from that template.

## Desktop dependencies

| Area | Observed configuration or dependency | Migration work |
| --- | --- | --- |
| Hyprland startup | `dot_config/hypr/hyprland.lua` loads Omarchy bootstrap, helpers, defaults and toggles | Translate behavior to the selected Hyprland version; verify Lua/API compatibility before reusing code |
| Session startup | Packaged defaults launch the shell, provisioning, monitor watcher, power setup, drive automount and browser prewarming | Separate required session services from Omarchy installation/update machinery |
| Window behavior | Personal override sets square corners; default rules and gestures come from Omarchy | Record effective layout, focus, gestures and app rules before replacing defaults |
| Aspect limit | Golden-ratio code in `looknfeel.lua` is commented out | Do not enable it merely because older repository documentation describes it |
| XWayland | Personal autostart sets Xft DPI to 144 | Preserve and test Steam and other X11 application sizing |
| Input | Local `input.lua` has no active overrides; packaged defaults supply repeat settings and touchpad behavior | Carry over intended defaults; Omarchy's Shift+Caps compose option depends on custom XKB data |
| Portals and authentication | Desktop session depends on system integration beyond the Hyprland config | Verify screen sharing, file pickers, polkit prompts and session environment on NixOS |
| Theme | Ghostty imports Omarchy's current theme; btop has an Omarchy theme symlink | Replace runtime Omarchy paths or deliberately package their producer; do not assume every app is currently fixed to Gruvbox |
| Theme hooks | Local hooks refresh the OWE daemon and retint Emacs | Decide whether to preserve these integrations; the hooks are outside chezmoi |
| Notifications and clipboard | Inherited bindings call Omarchy shell IPC | Provide notifications, history, do-not-disturb and clipboard history with equivalent bindings |
| Capture | Inherited bindings cover screenshots, recording, OCR, color picker and webcam overlay | Inventory which features are needed, then verify replacement tools and shortcut behavior |
| Screenshot destination | Repo sets `OMASNAP_SCREENSHOT_DIR` to `~/local-codex/screenshots` | Preserve the destination independently of the capture implementation |
| Lock and idle | Local shell JSON sets screensaver to 150 seconds and lock to 300 seconds | Preserve timings; verify lock, wake and suspend behavior independently |
| Laptop lid | Packaged bindings call Omarchy lid handlers | Recreate docked/undocked behavior without competing compositor and system lid handlers |

## Bar, dock and defaults on gimli

Source: `~/.config/omarchy/shell.json`.

- Opaque bar at the top; dock visibility is `hidden`.
- Left: menu and workspaces. Center: indicators, clock, world clocks, weather
  and update status. World clocks cover Los Angeles, Washington DC and London.
- Right: tray, keyboard layout, Tailscale, Dropbox, agents, Bluetooth, network,
  MV7+ microphone controls, audio, monitors and power.
- The tray configuration includes the Superwhisper panel.
- A separate plugin entry still names Voxtype settings. Its presence does not
  show that Voxtype is active.
- The local menu extension file contains examples only, with no active entries.

The terminal preference names Ghostty, the HTTPS/HTML associations name Google
Chrome, and Omarchy's agent and dictation defaults name Claude and Superwhisper.
The dock also pins Brave Origin. A pin is not evidence of the default browser.

No bar or launcher replacement is selected yet. Compare preserving Omarchy's
shell with replacing its components only after checking packaging and service
dependencies. The microphone panel, agents panel and dictation panel need
explicit parity decisions; a basic workspace bar does not cover them.

## Keyboard behavior to preserve

Personal bindings in `dot_config/hypr/bindings.lua`:

| Shortcut | Intent |
| --- | --- |
| Super+Shift+Alt+A | Claude web app |
| Super+Shift+C | Google Calendar |
| Super+Shift+E | Gmail |
| Super+Shift+Alt+E | Compose Gmail message |
| Super+Shift+Alt+G | Launch or focus Slack |
| Super+Shift+Alt+/ | Bitwarden |
| Super+Alt+V | Toggle the configured Tailscale exit node |

The personal config removes the X, X Post, Omawrite and language-switcher
bindings. Preserve those removals when rebuilding the shortcut set.

The inherited set is much larger: window tiling, workspaces, media keys,
application launching, menus, panel access, locking, capture, clipboard,
notifications and reminders. Super+C/V adapts to terminals, using
Ctrl+Shift+C/V there and Ctrl+C/V elsewhere. Preserve that behavior explicitly.
Export effective bindings from a running session before defining the final map.

## Applications and services

Package declarations remain authoritative in
[`../.chezmoidata/packages.yaml`](../.chezmoidata/packages.yaml) and
[`../dot_config/mise/conf.d/`](../dot_config/mise/conf.d/).
Do not maintain a second package list here.

| Integration | Evidence | Required work |
| --- | --- | --- |
| Tailscale | Repo service hook and exit-node script; configured bar widget | Daemon, user operator access, login, Taildrop receive, notifications and exit-node toggle |
| Dropbox | Repo service hook, local autostart entry, configured bar widget | Session startup, tray support, login and sync; preserve data outside declarative config |
| 1Password | Repo service hook and local autostart entry | Desktop/CLI integration, browser integration and first login; avoid competing CLI installations |
| Bitwarden | Repo declarations and personal shortcut | Desktop/CLI availability and launcher behavior |
| Superwhisper | Installed package, saved default and configured panel | Verify packaging, user service, audio access, hotkeys, model backends and auto-paste on both GPUs |
| Voxtype leftovers | Local user unit, settings plugin entry and post-update hook exist | Determine whether each is inactive legacy state; do not port or delete automatically |
| Emacs and OWE | Installed software, theme hooks and Emacs service override | Determine desired migration scope beyond the repository's primary editor configs |
| Other Omarchy apps | Locally installed Omarchy tools and desktop utilities | Audit launch/capture/file-viewing workflows before choosing replacements |
| Containers and games | Docker, Podman and Steam appear in the installed package inventory | Confirm needed workflows; capture daemon/storage/GPU requirements before installation |
| Printing and input methods | Local autostart entries exist | Verify actual printer/scanner and input-method requirements on each host |

Superwhisper's CLI can start its service even for inspection. It was not called
in this pass. Model selection, microphone selection and custom dictation keys
remain unverified. Its skill documentation was consulted to establish that
inspection behavior.

## Portable configuration and development workflows

- Reuse static editor and terminal-tool configs through Home Manager where
  practical. Keep generated Neovim plugin state writable and untracked.
- Translate chezmoi substitutions for home paths, platform detection,
  executable lookup and theme symlinks into explicit Nix configuration.
- Preserve the authoritative shared shell bodies in `.chezmoitemplates/`.
  Separate Omarchy startup, helpers and completions from portable shell behavior.
- Test PATH for interactive shells, login shells, GUI subprocesses and SSH
  commands. Current startup deliberately prioritizes mise and initializes
  micromamba around it.
- Establish Nix versus mise ownership before porting installers or `mup`.
  Existing mise locks and pipx sidecars have writable-state assumptions.
- Exercise the analysis/Jupyter environment installers and remote launcher.
  Their downloaded binaries and environment libraries need NixOS validation.
- Reuse the agent Git policy from `.chezmoitemplates/git-rewrite-policy.py`.
  Keep adapters derived from that source.
- Port Git signing preflight and explicit GPG paths. Keep SSH keys, GPG private
  material, browser profiles, service logins and local Git overrides outside
  the store and repository.
- Adapt `dotfiles-doctor` to NixOS ownership if retained. Do not run Arch package
  restoration, Ubuntu bootstrap or the current mise installer as Nix activation.

## Next checks before implementation

1. Obtain the same local-configuration inventory from `maxwell`, including
   effective monitors, lid behavior, power policy and peripherals.
2. From accessible desktop sessions, capture effective bindings, monitor
   settings and service enablement. Runtime checks were unavailable here.
3. Confirm which configured panels and optional Omarchy tools are used. Resolve
   shell replacement and Emacs/OWE scope from those requirements.
4. Audit Nix package/module availability for the required integrations,
   especially Superwhisper, Omarchy desktop tools and both graphics platforms.
5. Choose package ownership and flake inputs, then build the common shell/editor
   configuration and a minimal Hyprland session before adding desktop parity.
6. Inspect disk layouts, encryption, boot configuration and backup requirements
   separately before planning physical installation. No disk changes are part
   of this inventory.
