# Repository guidelines

## Project structure
- `.chezmoi.toml.tmpl` bootstraps chezmoi and selects the repo root as `sourceDir`.
- The repo root is the chezmoi source state for files under `$HOME`.
- `.chezmoidata/` carries template data; `.chezmoitemplates/` carries bodies shared
  between several rendered files.
- `homebrew/`, `docs/` and the top-level Markdown are repo content. `.chezmoiignore`
  lists them and they are never applied to `$HOME`.

## Branching
- Keep macOS/Linux configs on `main`.
- Use the separate `windows` branch for native Windows history.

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
  platform.
- Pin the mise binary itself under `mise` in `.chezmoidata/versions.yaml`, with
  a checksum per platform. `run_before_00-install-mise.sh.tmpl` installs it into
  `~/.local/bin` on every host. Other hooks call `$HOME/.local/bin/mise` by path.
  Do not add mise to the Brewfile or the Omarchy package list.
- Ubuntu support targets 26.04 x86_64 headless hosts. Keep distribution
  detection in `.chezmoitemplates/ubuntu-detect.tmpl`. The Ubuntu before-hook
  applies native files/packages, including its APT recommendation policy; the
  shared tool hook applies tools only. Chezmoi owns dotfiles and shell startup.
- Keep mise declarations as plain TOML: installation and locking read the
  source files directly, without chezmoi rendering.
- `dot_config/mise/mise.lock` and `homebrew/Brewfile` are repo content. Never
  apply them to `$HOME`; mise rewrites its lock in place and a second copy
  diverges. `brew-switch` reads the Brewfile from the source tree.
- Every mise invocation reads `dot_config/mise` in the source tree. The hooks
  and `mup` set `MISE_CONFIG_DIR` themselves, `.chezmoitemplates/shell-env.sh`
  exports it for shells, and `dot_config/uwsm/env.d/50-dotfiles-mise.tmpl`
  exports it for Omarchy's desktop session. Keep those in step. Chezmoi applies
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
  in the PowerShell profile on the `windows` branch; keep their `--platform`
  lists identical, since `mise lock` prunes any platform a run omits.
  `.github/workflows/mise-lock.yml` runs the same lock command nightly.

## Testing
- `python3 .chezmoitemplates/test_git_rewrite_policy.py` covers the agent git
  policy.
- `python3 .chezmoitemplates/test_ubuntu_bootstrap.py` renders and exercises the
  Ubuntu bootstrap hook with a fake mise executable; it makes no system changes.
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
  lock workflow and `mup` run the same lock command.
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
- Put native Windows changes on the `windows` branch.
- Keep `dot_config/nvim/lazy-lock.json` untracked; it is per-machine.
