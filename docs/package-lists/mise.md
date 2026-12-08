# mise tool list

mise installs the same language runtimes and user-level CLI tools on macOS,
Omarchy, Ubuntu, and native Windows. The plain TOML files in
[`dot_config/mise/conf.d/`](../../dot_config/mise/conf.d/) declare tool versions
under `[tools]`. Read those files for the lists. Ubuntu also has native package
declarations under `[bootstrap.packages]`; those are applied through APT.

The source files must remain plain TOML. Installation and locking read them
directly through `MISE_CONFIG_DIR`, without chezmoi rendering. Chezmoi applies
the shared declarations to every POSIX host and the Ubuntu native declaration
file only to Ubuntu. Native Windows gets no copy; mise there reads the source
tree, including the winget packages in `conf.d/30-windows.toml`.

Most tools carry exact pins. The coding agents, `gh` and `usage` track `latest`
by design, and Rust tracks the stable release channel. On every supported host,
[`dot_config/mise/mise.lock`](../../dot_config/mise/mise.lock) resolves the
declarations to reviewable versions and checksums for `linux-x64`,
`macos-arm64` and `windows-x64` wherever the backend exposes a fixed artifact.
The Rust entry stays `stable`, and rustup resolves that channel when mise
installs or updates it.

The lock is never copied into `$HOME`. On POSIX hosts an apply symlinks
`~/.config/mise/mise.lock` to the source copy instead, because mise names locked
pipx installs after their `uv.lock` sidecar. Without that link, interactive
`mise` cannot find them, reports them missing and reinstalls them each time
they run. With `lockfile = true`, the link also makes interactive shells resolve
floating declarations to the locked versions, the same ones the apply hook and
`mup` install.

Native Windows has no link, because creating a symlink there needs Developer
Mode. `run_onchange_after_windows-user-env.ps1.tmpl` instead persists
`MISE_CONFIG_DIR` as a user variable pointing at `dot_config/mise` in the source
tree, so interactive mise reads the declarations and lock in place. Chezmoi
skips `~/.config/mise` there. A process started before the first apply does not
have the variable until it restarts.

The shared `lockfile_platforms` setting limits automatic locking and plain
`mise lock` to those targets. `mup` also passes explicit platform flags.
Mise always includes the current host when using the setting, so running on
an unsupported host can still add that host's platform.

Mise obtains GitHub credentials through `gh auth token` for the requested host,
including credentials stored in the system keyring. Sign in on each machine
with `gh auth login --hostname github.com`. No token is stored in these dotfiles.
Use `mise token github` to check the selected source with the token masked.
An existing `MISE_GITHUB_TOKEN`, `GITHUB_API_TOKEN`, or `GITHUB_TOKEN` takes
precedence over the credential command. Authentication helps with API rate
limits; connection timeouts may still need separate investigation.

## Overlap with Omarchy packages

Omarchy ships its own `herdr`, `usage` and `tree-sitter-cli` packages, so on
Omarchy those commands exist twice. The mise shims lead `/usr/bin` on
`PATH`, so the pinned version is the one that runs. That overlap is chosen
rather than tolerated. Pinning one version per tool across supported hosts is
worth more here than deferring to whatever Arch last shipped, which has trailed
the pinned versions, in `usage`'s case by a major release. Nothing uninstalls
the system copies, so anything invoking them by absolute path still gets the
packaged build.

`herdr` is the one to watch. Omarchy migration `1786273938` removes a
mise-installed `herdr` precisely because a stale client can shadow the packaged
one with an older wire protocol, and this declaration puts it back. If an
Omarchy update ever moves the herdr protocol, either bump the pin here in the
same session or drop the `herdr` line and let the package own it again.

The 1Password CLI goes the other way. On Omarchy the `1password-cli` package
owns `op`, because the 1Password desktop app unlocks the CLI only when the
binary carries the setgid `onepassword-cli` group, which the package sets and a
mise install cannot. Its declaration therefore sits alone in
`conf.d/16-1password-cli.toml`. `.chezmoiignore` keeps that file out of
`~/.config/mise` on Omarchy, and the install hook, which reads the source tree,
sets `MISE_DISABLE_TOOLS` there and removes any mise copy left from before.
macOS and Ubuntu keep the mise `op`, and the lock still covers every platform.

Pixi is managed only by mise on every supported host. Do not add it to pacman or
Homebrew package lists. `~/.pixi/bin` stays on PATH for tools installed through Pixi
itself.

## Conflicting mise configs

`~/.config/mise/config.toml` outranks the managed `conf.d` file, and so does a
stray `conf.d/20-macos.toml`. `run_before_10-migrate-retired-configs.sh` removes
either one when its contents match an audited version, and preserves and warns
about anything else. The audited versions include the stock configuration
captured during the Omarchy VM cold-start review.
If it warns, inspect the preserved file and move any declarations or settings
you still want into `10-dotfiles.toml`, then remove the conflicting file. A
different stock release still needs review; the migration never deletes a file
based on its location alone. Check the effective selection afterwards with
`mise ls --current` and `mise which <command>`.

On native Windows, `mise use -g` and `mise settings set` write into the source
tree, as `dot_config/mise/config.toml`. Git and chezmoi both ignore that file,
so it reaches no other host, but it still outranks `conf.d/` on that machine.
Move anything worth keeping into `conf.d/` and delete it.

## Installation and updates

`run_onchange_after_mise-install.sh.tmpl` (and its native Windows counterpart,
`run_onchange_after_mise-install.ps1.tmpl`) hashes every
managed `conf.d/*.toml` filename and body, plus the shared lock. Adding,
editing, or removing a configuration file retriggers installation. It invokes
only the tools phase of `mise bootstrap --locked`; chezmoi owns dotfiles and
shell activation.

The npm and pipx installers are themselves pinned mise tools. Mise installs
those dependencies before their consumers, including on a fresh host with no
system copies. The terminal tool declarations also replace explicit native
package declarations. Existing Omarchy copies may remain as distribution
packages; mise's PATH takes precedence. On macOS, apply the tool installation
before a `brew-switch` that removes the old native declarations.

After editing a declaration, refresh the lock without bumping unrelated tools:

```bash
MISE_SYSTEM_CONFIG_DIR="$(mktemp -d)" \
MISE_CONFIG_DIR="$(chezmoi source-path)/dot_config/mise" \
  mise --cd / lock --global --platform linux-x64 \
    --platform macos-arm64 --platform windows-x64
chezmoi apply
```

The install hook and `mup` use `/` as the working directory so a project's local
mise config cannot add tools or change the versions selected for this operation.

Run `mup` to update the floating tools. It resolves every declared tool for
`linux-x64`, `macos-arm64` and `windows-x64` no matter which
machine runs it,
then installs what the lock holds for that machine. Refreshing the lock is
deliberately not a per-machine job. `mise lock` prunes the entries a run does
not resolve, so a host-scoped refresh drops the other platforms' artifacts for
every tool it moves, and a Linux-scoped one deletes the macOS- and Windows-only
records outright. On native Windows, `mup` is a
PowerShell function in the managed profile with the same platform list. Review
and commit the resulting `dot_config/mise/mise.lock` change.

`mup` does not update the mise binary. Every POSIX host runs the same upstream
release, pinned by version and per-platform tarball checksum under `mise` in
[`.chezmoidata/versions.yaml`](../../.chezmoidata/versions.yaml).
`run_before_00-install-mise.sh.tmpl` runs before every other hook on each
apply. When `~/.local/bin/mise` reports a different version, it downloads the
pinned tarball, verifies its checksum, and installs the binary, man page and
zsh and bash completions. It also installs mise's self-update instructions
file, which disables `mise self-update` and points at the pin. The other hooks
call `~/.local/bin/mise` by path.

To update mise, change the version and both checksums, taking the checksums
from the release's `SHASUMS256.txt`. Then apply on each host, and after that
run `mup`. The tool installation hook also reruns when the pin changes. A shared version
means a lock refresh gives the same result whichever host runs it. Native Windows
is not pinned; winget owns mise there, so keep it at the pinned release or newer.

Omarchy's `mise-bin` package stays installed, because Omarchy's own scripts
call mise. `omarchy update` keeps upgrading it, but `~/.local/bin` precedes
`/usr/bin` on the managed PATH, so the pinned release is the one that runs.
Both binaries share the same data directory. `dotfiles-doctor` warns when `mise`
on PATH resolves anywhere other than `~/.local/bin/mise`.

Run `dotfiles-doctor` to report duplicate manual installs. On Omarchy it ignores
audited stock launchers only when their location and complete contents match. Modified launchers still produce a
warning. The managed mise shims precede the stock launchers on PATH.

The doctor also reports untracked installs: versions that mise considers
prunable, excluding every version retained by the source-tree lock. It gets
them from `mise-untracked`, which prints one `<tool>@<version>` per line and
changes nothing by default. Review the list, then run `mise-untracked --remove`
to uninstall all of it after a confirmation prompt (`--yes` skips the prompt and
is required without a terminal), or use `mise uninstall <tool>@<version>` for
only the versions you choose.
Prefer it to `mise prune --tools`, because it also keeps every version the
source lock retains. The drift report changes nothing.

mise hides releases younger than a day, so a compromised publish has time to be
pulled before it lands here. The coding agents ship several times a day, which
is the whole reason they float, so `minimum_release_age_excludes` in the shared
configuration waives the cooldown for those entries only. It belongs in the
configuration rather than in `mup`'s environment because `mise lock` and
`mise install` both read it. Waiving the cooldown for the version bump alone
would resolve a version that the install, and every later `chezmoi apply`, then
refuses.
