# Omarchy Linux package list

This repo supports Omarchy 4 on x86_64 Linux and on aarch64 (Asahi Linux on
Apple Silicon).
[`../../.chezmoidata/packages.yaml`](../../.chezmoidata/packages.yaml) is the
source of truth for the required pacman and AUR packages. Read that file for the
list. This page covers how the hooks treat it and which desktop files the repo
owns.

Detection is broader than the support policy. The
`.chezmoitemplates/omarchy-detect.tmpl` partial also recognizes the legacy
Omarchy 3 clone, so an older installation does not silently take the
non-Omarchy branch, though the package hooks still require the Omarchy 4
dispatcher. The partial checks `OMARCHY_PATH`, which `omarchy dev link`
repoints, then `ID=omarchy` in `/etc/os-release`, `/usr/share/omarchy`, and the
legacy `~/.local/share/omarchy` clone. Only `OMARCHY_PATH` depends on the
environment, so an apply from a systemd unit, a cron job or
`ssh host chezmoi apply` resolves just as well as an interactive one.

## Omarchy-specific layer

Chezmoi manages these desktop files only on hosts where it detects Omarchy:

- `~/.config/hypr/bindings.lua`, `hyprland.lua` and `looknfeel.lua`

Chezmoi creates `~/.config/hypr/monitors.lua` only when it is missing. The
hostname-specific template seeds a new machine, then Omarchy owns the file so
changes made with its monitor-scaling control survive later applies. Delete the
file before an apply to seed it again.

The single-window aspect limit is global. `looknfeel.lua` enables the golden
ratio limit when any enabled display is wider than that ratio and disables it
otherwise. It reevaluates the limit after config reloads and monitor changes, so
docking and undocking do not depend on the hostname.

The rest of `~/.config/hypr` belongs to the package. A file identical to the
shipped default only pins a stale copy, and Omarchy's update migrations rewrite
those files in place, which a later apply would revert. `/etc/skel/.config/hypr`
provisions them on a fresh account.

Omarchy's shell layer is not applied either. It is loaded at runtime from
whichever root the detection finds. `shell-env.sh` sources
`default/bash/env-bootstrap`, `shell-interactive.sh` sources the
`default/bash/fns` helper functions for Bash only, and `~/.bashrc` loads the
`omarchy` dispatcher's completions. zsh receives a native port of `tdl` rather
than the full Bash helper set. See [../shell-startup.md](../shell-startup.md).

## System packages

Every `chezmoi apply` asks Omarchy to restore missing entries from the manifest.
The hooks are additive. They never remove unlisted packages, so packages
installed by hand stay installed.

Removing an entry from the manifest does not uninstall it. Remove that package
by hand if it is no longer wanted. A no-op apply does not prompt for sudo;
`omarchy pkg add` asks only when it finds a missing pacman package.

Keep packages Omarchy can install through pacman under `pacman`, including
packages from Omarchy's own repository. Put packages that need `yay` under
`aur`. The required pacman hook runs before mise setup. The AUR hook runs last,
so a failed optional package does not stop mise or local project trust from
being configured. Both hooks skip package restoration with a warning when the
Omarchy 4 dispatcher is unavailable.

Before the first apply, check that the machine's graphics setup has installed a
Vulkan provider:

```bash
pacman -T vulkan-driver
```

Success produces no output. If the dependency is missing, choose a provider for
the actual GPU or an explicit software-rendering provider for a VM, then install
it with `omarchy pkg add <chosen-vulkan-provider>`. Provider selection belongs to
the machine and is not declared in the shared manifest. The required package
hook stops before installing anything when this prerequisite is missing, so
Zed's dependency cannot silently select pacman's first provider. An installed
provider satisfies this check; it does not prove that hardware acceleration
works. Verify application rendering on the target machine.

Three rules constrain what goes in the manifest:

- Stock Omarchy owns the `tldr` command through its `tldr` package. Do not add
  `tealdeer`; the two packages conflict.
- mise owns Rust and installs rustup with the stable toolchain. Do not add a
  system `rust` or `rustup` package. The same goes for Pixi, which
  [mise](mise.md) owns on every supported host.
- `zsh` has to stay in the manifest. It is not part of a stock Omarchy install,
  and this repo is zsh-first: `~/.bashrc` hands off to zsh whenever it is
  present. Leave the package out and every login lands in the bash fallback.

The desktop platforms use different fonts. Ghostty's
font chain names `JetBrainsMono Nerd Font`, which Omarchy already ships, so the
manifest does not list it. The preferred CaskaydiaCove face has no Omarchy
package and is macOS only, from `homebrew/Brewfile`.

Web apps and Omarchy desktop defaults are not tracked here. Omarchy manages
them. Theming is not wired to Omarchy either. Every config names Gruvbox
directly, so switching the Omarchy theme changes the desktop chrome and leaves
the terminal, editors and btop alone.

## Post-apply services

The package hook installs the Tailscale, Dropbox and 1Password packages. The
last apply hook, `run_after_zz-omarchy-services.sh.tmpl`, then runs Omarchy's
own service installers, the ones its Install > Service menu uses, for any
service that is not fully set up:

```bash
omarchy install service tailscale
omarchy install service dropbox
omarchy install service 1password
```

Each installer runs only while something is missing, so a configured host
skips them all. The Tailscale installer waits for a browser login and all of
them use sudo, so the hook runs them only when `chezmoi apply` runs from a
terminal in the desktop session. A headless or SSH apply names what is missing and
continues, and the commands above finish the job by hand.

The Tailscale installer uses elevated privileges to enable `tailscaled`, opens
the browser login, grants the local user operator access, enables Taildrop
receive, and adds the bar plugin. Review the tailnet's DNS and advertised routes
before accepting them. Verify the result with:

```bash
systemctl is-enabled tailscaled
tailscale status
tailscale debug prefs
```

The Dropbox installer adds its service dependencies, starts the daemon inside
the desktop session, and adds the bar plugin. The hook also restarts Dropbox
through the installer when it is not running. Finish the account login in the
browser, then verify it:

```bash
dropbox-cli status
```

The 1Password installer adds the app and its CLI, writes Chromium's extension
policy when Chromium is installed, and opens the app. The `1password-cli`
package owns `op` on Omarchy because its `/usr/bin/op` carries the setgid
`onepassword-cli` group, which the desktop app requires before it unlocks the
CLI. A mise copy would shadow it on `PATH` without that group, so mise disables
`op` on Omarchy; the mise package list explains the split. Turn on the app's
CLI integration in its developer settings, then verify it:

```bash
command -v op # /usr/bin/op
op whoami
```

Bitwarden has no service installer. Omarchy's menu entry only installs and
opens the packages the manifest already lists.

The same hook keeps Superwhisper as the dictation backend and Voxtype off the
host. When Superwhisper is missing or is not the default backend, it runs
`omarchy install dictation superwhisper --background`, which installs the
package, sets a `Ctrl+Alt+Space` toggle shortcut and makes it the default. When
Voxtype is installed, it then runs `omarchy remove dictation voxtype`. Verify
the result with:

```bash
omarchy default dictation # superwhisper
pacman -Qq voxtype-bin    # package not found
```

The shared manifest does not manage Ollama. Its CPU, NVIDIA, AMD and Vulkan
packages are per-machine choices, and most hosts do not need one. On a host that
does, choose the package and model locally, then verify the service:

```bash
ollama_package=ollama # or ollama-cuda, ollama-rocm, or ollama-vulkan
omarchy pkg add "$ollama_package"
sudo systemctl enable --now ollama
ollama pull <chosen-model>
systemctl is-active ollama
ollama list
```

The package hook is additive, so removing Ollama from the manifest does not
uninstall it from a machine that already has it.

## Refreshing Hyprland config

`omarchy refresh hyprland` runs `omarchy-refresh-config` over all seven shipped
Hypr files. Three are managed by this repo and one is seeded only when missing:

| File | Owner |
| --- | --- |
| `hyprland.lua` | this repo |
| `bindings.lua` | this repo |
| `looknfeel.lua` | this repo |
| `monitors.lua` | seeded once by this repo, then yours and Omarchy's |
| `input.lua` | Omarchy |
| `autostart.lua` | Omarchy |
| `.luarc.json` | Omarchy |

Each refresh replaces the file with the packaged default. If an existing file
differs, it keeps a backup at `<name>.bak.<epoch>`; identical files leave no
backup. This overwrites the three managed files and the current monitor setup.
`omarchy refresh config hypr/<file>` on a single managed file does the same.
The full Hyprland refresh also resets the runtime toggle flags under
`~/.local/state/omarchy/toggles/hypr/`, which chezmoi does not restore.
`hyprsunset.conf` is a separate refresh target and is not touched by this command.

To restore the repo configuration after a refresh, run this in a terminal.
Chezmoi asks how to handle files changed since its last apply. Review the diff
and choose `overwrite` for each managed file whose repo version you want back:

```bash
chezmoi apply
chezmoi status --exclude=scripts .config/hypr
chezmoi diff --exclude=scripts .config/hypr
hyprctl reload
hyprctl configerrors
```

An unattended apply cannot answer those prompts. After reviewing the changes,
you can explicitly overwrite just the three managed files without running
package or other scripts:

```bash
chezmoi diff --exclude=scripts \
  ~/.config/hypr/hyprland.lua ~/.config/hypr/bindings.lua ~/.config/hypr/looknfeel.lua
# Run only after deciding to restore these files from the repo.
chezmoi apply --force --exclude=scripts \
  ~/.config/hypr/hyprland.lua ~/.config/hypr/bindings.lua ~/.config/hypr/looknfeel.lua
hyprctl reload
hyprctl configerrors
```

That restores `hyprland.lua`, `bindings.lua` and `looknfeel.lua` only.
`monitors.lua` is a `create_` target, so chezmoi writes it when it is missing
and leaves existing content alone. A refresh leaves the stock file in place and
`chezmoi apply` will not overwrite it. To recover your previous monitor layout,
copy the selected `monitors.lua.bak.<epoch>` backup back to `monitors.lua`.
To go back to the repo's seed instead, delete the file first:

```bash
rm ~/.config/hypr/monitors.lua
chezmoi apply
hyprctl reload
hyprctl configerrors
```

Check the restored scale against the `.bak` copy before deleting it, because any
scale chosen through Omarchy's monitor menu lives in that file rather than in
this repo.

Retained `.bak.<epoch>` files are unmanaged and remain in `~/.config/hypr/`.
Inspect them before removing selected backups by hand:

```bash
ls ~/.config/hypr/*.bak.*
```

Use `omarchy refresh config hypr/<file>` to refresh only `.luarc.json`,
`input.lua`, or `autostart.lua` when you want their packaged defaults without
overwriting the repo configuration or monitor layout.

## aarch64 hosts

On Asahi Linux, Omarchy's repository supplies aarch64 builds of the packages in
the manifest, so one manifest serves both architectures. Arch Linux ARM does not
ship `shellcheck`, so the hooks install `shellcheck-bin` from the AUR there and
the official `shellcheck` package on x86_64. The two packages conflict, so a
host must never receive both. Before adding a package
to the manifest, check that `pacman -Si <name>` lists `aarch64` or `any`.

Omarchy 4.5 declares its own tools in `/etc/mise/conf.d`. Plain `mise lock
--global` picks them up and fails on artifacts some platforms lack, so `mup`
points `MISE_SYSTEM_CONFIG_DIR` at an empty directory for the lock step. Do the
same when refreshing the lock by hand.
