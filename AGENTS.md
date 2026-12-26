# Repository guidelines

## Project structure
- `.chezmoi.toml.tmpl` bootstraps chezmoi and selects the repo root as `sourceDir`.
- The repo root is the chezmoi source state for files under `$HOME`.
- `.chezmoidata/` carries template data; `.chezmoitemplates/` carries bodies shared
  between several rendered files.
- `homebrew/`, `docs/` and the top-level Markdown are repo content. `.chezmoiignore`
  lists them and they are never applied to `$HOME`.

## Branching
- `main` holds every platform, native Windows included. Skip a file on the hosts
  that cannot use it in `.chezmoiignore.tmpl`; do not keep a platform branch.

## Commands
- `chezmoi apply` applies the dotfiles from the configured source tree.
- `chezmoi apply --dry-run --refresh-externals=never` previews changes without
  updating pinned externals.
- `chezmoi execute-template --file <path>` renders a template for verification.

## Style and naming
- YAML uses 2-space indentation; keep list ordering stable in `.chezmoidata/*.yaml`.
- Keep config files in their chezmoi destination layout at the repo root (for
  example, `dot_config/starship.toml`).
- Shared shell bodies in `.chezmoitemplates/` are included into both zsh and bash
  startup files, so they must stay POSIX: no arrays, no zsh glob qualifiers.
- Environment files follow `<name>_environment.yml` (for example,
  `analysis_environment.yml`).

## Editing rules
- Edit shared shell bodies in `.chezmoitemplates/shell-*.sh`, never the rendered
  `dot_zshrc.tmpl` / `dot_bashrc.tmpl` copies of them.
- Edit the agent git policy in `.chezmoitemplates/git-rewrite-policy.py`, never the
  per-tool hook adapters that include it.
- Edit Omarchy detection in `.chezmoitemplates/omarchy-detect.tmpl`, never the
  `$omarchy` variables in `.chezmoiignore.tmpl` and
  `dot_config/ghostty/config.tmpl` that include it.
- Declare runtimes and global CLI tools in `dot_config/mise/conf.d/`, Omarchy
  system packages in `.chezmoidata/packages.yaml`, and macOS system packages
  in `homebrew/Brewfile`. Ubuntu native packages belong in `[bootstrap.packages]`
  in `dot_config/mise/conf.d/20-ubuntu.toml`. Do not declare the same tool in
  mise's `[tools]` and a system package list. Native Python remains an OS
  dependency; mise owns the development interpreter. The 1Password CLI is
  split by host instead: Omarchy's `1password-cli` package owns `op` there, so
  everything that sets `MISE_CONFIG_DIR` on Omarchy also sets
  `MISE_DISABLE_TOOLS=aqua:1password/cli`, and the mise install hook removes
  any mise copy; mise owns `op` everywhere else. The lock keeps `op` for every
  platform. `gcloud` is split the same way: winget owns it on native
  Windows, where mise's archive needs Developer Mode to extract, and mise owns
  it everywhere else.
- Hermes Agent is not a mise tool: upstream supports only its desktop app and its
  own installer. The Brewfile and the Omarchy package list own `hermes-desktop`,
  and `run_after_zz-install-hermes.sh.tmpl` runs the installer pinned under
  `hermes` in `.chezmoidata/versions.yaml` on Ubuntu. Keep the no-op `PATH=` line
  in `shell-path.sh`, `dot_zprofile` and `dot_bash_profile`; without it that
  installer edits the managed startup files.
- Pin the mise binary itself under `mise` in `.chezmoidata/versions.yaml`, with
  a checksum per platform. `run_before_00-install-mise.sh.tmpl` installs it into
  `~/.local/bin` on every POSIX host; mise on native Windows is not pinned. Other
  POSIX hooks call `$HOME/.local/bin/mise` by path. Do not add mise to the
  Brewfile or the Omarchy package list.
- Ubuntu support targets 26.04 x86_64 headless hosts. Keep distribution
  detection in `.chezmoitemplates/ubuntu-detect.tmpl`. The Ubuntu before-hook
  applies native files/packages, including its APT recommendation policy; the
  shared tool hook applies tools only. Chezmoi owns dotfiles and shell startup.
- NixOS support targets x86_64 headless hosts. Keep distribution detection in
  `.chezmoitemplates/nixos-detect.tmpl`. The host's NixOS configuration owns
  system packages; do not add a NixOS package hook here.
- Keep mise declarations as plain TOML: installation and locking read the
  source files directly, without chezmoi rendering.
- `dot_config/mise/mise.lock` and `homebrew/Brewfile` are repo content. Never
  apply them to `$HOME`; mise rewrites its lock in place and a second copy
  diverges. `brew-switch` reads the Brewfile from the source tree.
- Every mise invocation reads `dot_config/mise` in the source tree. The hooks
  and `mup` set `MISE_CONFIG_DIR` themselves, `.chezmoitemplates/shell-env.sh`
  exports it for shells, and `dot_config/uwsm/env.d/50-dotfiles-mise.tmpl`
  exports it for Omarchy's desktop session, and
  `run_onchange_after_windows-user-env.ps1.tmpl` persists it on native Windows.
  Keep those in step. Chezmoi applies
  no conf.d, lock or sidecars to `~/.config/mise`. Never copy or symlink the
  lock into `$HOME`: interactive writes through such a link, such as the
  `mise up` that `omarchy update` runs, rewrote the shared lock from a different
  config, dropping tools and moving the sidecars to `.mise/locks/`.
  `mise use -g` writes the gitignored `dot_config/mise/config.toml`; `mup` and
  the install hook refuse to run while it exists.
- The docs under `docs/package-lists/` explain ownership rules and manual steps.
  The declarations themselves are the package list. Do not copy package names,
  versions or counts into the docs, where they go stale.
- `mise.lock` covers `linux-x64`, `macos-arm64` and
  `windows-x64`. `mup` exists twice, in `dot_local/bin/executable_mup.tmpl` and
  in `dot_config/powershell/Microsoft.PowerShell_profile.ps1`; keep their
  `--platform` lists identical, since `mise lock` prunes any platform a run omits.
  `.github/workflows/mise-lock.yml` runs the same lock command nightly.
- Native Windows packages belong in `[bootstrap.packages]` in
  `dot_config/mise/conf.d/30-windows.toml`, using mise's `winget:` backend.
- Native Windows has no interpreter for a bash/sh `run_` script, so chezmoi
  fails to fork/exec one outright rather than just misbehaving. `.chezmoiignore.tmpl`
  excludes the shared scripts that assume a POSIX host under its
  `eq .chezmoi.os "windows"` block. Give such a script a `.ps1` counterpart
  rather than removing the exclusion, as `run_onchange_after_mise-install.ps1.tmpl`
  does for the mise tools install. Skip Windows-only scripts and targets on
  every other host: chezmoi cannot run a `.ps1` script there.
- Native Windows must work without Developer Mode, so create no symlinks there:
  no `symlink_` targets, `mklink` without `/J`, or
  `New-Item -ItemType SymbolicLink`. Never hard-link a file mise rewrites, since
  mise replaces it on every write.
  `run_onchange_after_windows-user-env.ps1.tmpl` persists `MISE_CONFIG_DIR` as a
  user variable pointing at `dot_config/mise` in the source tree, and
  `.config/mise` is skipped there. `mise use -g` and `mise settings set` then
  write `dot_config/mise/config.toml`, which is gitignored and chezmoi-ignored;
  put lasting changes in `conf.d/`.
- The Windows theme switcher is `dot_config/omarchy-windows/theme.ps1`, a port
  of Omarchy's theme commands that reads Omarchy's theme format. Keep its
  colour resolution in step with Omarchy's `omarchy-theme-color`. Pin the
  stock themes with `omarchy.url` in `.chezmoidata/versions.yaml`; never
  let the themes external apply outside Windows, where
  `~/.local/share/omarchy` is Omarchy itself. See docs/windows-themes.md.

## Testing
- `python3 .chezmoitemplates/test_git_rewrite_policy.py` covers the agent git
  policy.
- `python3 .chezmoitemplates/test_ubuntu_bootstrap.py` renders and exercises the
  Ubuntu bootstrap hook with a fake mise executable; it makes no system changes.
- `python3 .chezmoitemplates/test_hermes_install.py` renders the Ubuntu Hermes hook
  and runs it against a fake installer in a temporary home, offline. It also
  checks that the startup files already satisfy the installer's PATH check.
- `python3 .chezmoitemplates/test_mise_install.py` renders the mise install hook
  and runs it against a fake release in a temporary home, offline.
- `python3 .chezmoitemplates/test_mise_untracked.py` renders `mise-untracked` and
  runs it against a fake mise and lock, offline.
- `python3 .chezmoitemplates/test_migrate_retired_configs.py` renders the
  retired-config migration and checks its `~/.config/mise` cleanup in a
  temporary home, offline.
- `python3 .chezmoitemplates/test_omarchy_services.py` renders the Omarchy
  service hook and runs it against fake `omarchy`, `tailscale` and system
  commands; it makes no system changes.
- `python3 .chezmoitemplates/test_mise_lock_workflow.py` checks that the nightly
  lock workflow and both `mup`s run the same lock command.
- For changes that affect installation, run
  `chezmoi apply --dry-run --refresh-externals=never` and verify the rendered
  dotfiles.
- For a template change, `chezmoi execute-template --file <path>` is faster than a
  dry-run apply.

## Commits and pull requests
- Commit messages are short, imperative summaries without prefixes (for example,
  `Update lazy.nvim config`, `Add mambarc`).
- PRs should include a brief summary, affected tools or paths, and how you verified
  changes (for example, `chezmoi apply --dry-run --refresh-externals=never`).
- Link related issues. Add screenshots only for UI-facing config changes.

## Configuration and security
- Do not commit secrets. Prefer the system credential manager or tool-specific
  authentication files outside the source tree. Use the untracked
  `~/.config/shell/extras.sh` only when no safer option exists, and keep it mode
  0600.
- This personal repo retains employer addresses in older commit metadata. Do not
  add employer hostnames, addresses, private signing keys or internal paths to
  the current tree or new commits.
- Keep `dot_config/nvim/lazy-lock.json` untracked; it is per-machine.
