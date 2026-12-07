# Handoff: bring native Windows support onto `main`

For an agent working on a native Windows machine, in this chezmoi source repo
(`chezmoi source-path`). Written on 2026-12-07 from a Linux host. Facts about
branches and commits were true then. Run `git fetch origin` and re-check them
before you rely on them.

Delete this file in the last commit of the Phase 1 PR. Any lasting content
belongs in `docs/cold-start.md`, `docs/shell-startup.md` and `AGENTS.md`.

## Outcome

- Windows support lives on `main`, enabled or skipped according to
  `.chezmoi.os`. The `windows` branch is retired.
- `chezmoi apply` works on native Windows **without Developer Mode**, and
  behaves exactly as before on macOS, Omarchy and Ubuntu.
- Phase 1 is one PR to `main`: the merge plus the fixes that block it. Phase 2
  is the path cleanup, in a follow-up PR.

## Decisions already made (do not reopen)

1. **One source tree.** There will be no long-lived Windows branch. Two
   branches meant two copies of the mise declarations and the lock, and the
   `windows` copy drifted.
2. **No Developer Mode.** Do not create symlinks on Windows: no chezmoi
   `symlink_` entries, no `mklink` without `/J`, no
   `New-Item -ItemType SymbolicLink`. These are allowed: regular files,
   copies, and directory junctions (`mklink /J`, which needs no elevation and
   no Developer Mode). Do not hard-link anything mise rewrites. mise replaces
   files by writing a new one and renaming it, which breaks a hard link
   silently.
3. **mise TOML is the only list of tools and packages.** That means
   `dot_config/mise/conf.d/*.toml`, plus `[bootstrap.packages]` for winget.
   On any conflict, `main`'s pins and `main`'s `mise.lock` win. Never edit the
   lock by hand. Regenerate it with `mup`.
4. **Out of scope:**
   - a planned chezmoi plugin ("sous") that will later replace these hooks;
   - pinning mise on Windows;
   - any change to macOS or Linux behaviour beyond skipping Windows files on
     those hosts.

## Repo rules to follow

These come from `AGENTS.md`, and git hooks enforce some of them.

- Commit messages: short imperative summaries without prefixes, such as
  `Gate PowerShell hooks off POSIX hosts`.
- Never `git add -A` or `git add .`. Add explicit paths.
- Never rebase, amend, force-push or push to `main`. Open a PR from a branch.
- Never commit secrets, employer hostnames or addresses, or internal paths.
- Shared shell bodies in `.chezmoitemplates/shell-*.sh` stay POSIX.
- A PR description has a summary, the affected paths, and how you verified
  the change.
- Line endings: the merged `.gitattributes` sets `* text=auto eol=lf`. Keep
  every file LF.

## Verified state (2026-12-07)

| Item | Value |
|---|---|
| `origin/main` | `d9aa420` |
| `origin/windows` | `e8d3281`, 25 commits that `main` lacks |
| Merge base | `b7d1326` |
| Trial merge (`git merge-tree --write-tree origin/main origin/windows`) | **Clean, no conflicts.** The result is `origin/main` plus 27 files (+1489/−1). |
| mise files in the merge result | `conf.d/*`, `mise.lock` and `locks/**` are identical to `origin/main`. |
| Older pins on `windows` (uv 0.13.10, ty 0.0.113, jj 0.47.1, pixi 0.85.0, `npm:@doist/todoist-cli`, 1Password CLI 2.42.0) | The branch is just behind `main`. The merge takes `main`'s versions. **Do not "restore" these older pins.** |

## Phase 1: the merge PR

### 1.1 Set up and record your environment

1. Record the following in the PR description:
   - the Windows edition and build;
   - `pwsh -v`, and `powershell -c '$PSVersionTable.PSVersion'`;
   - `chezmoi --version` and `mise --version`. Windows mise is not pinned yet;
     the POSIX hosts pin 2026.11.15 in `.chezmoidata/versions.yaml`, so use
     that release or newer;
   - the Developer Mode state:
     `reg query HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock /v AllowDevelopmentWithoutDevLicense`
2. Test with Developer Mode **off**. Turn it off for testing, or use Windows
   Sandbox or a fresh local user account. If none of these is possible, say so
   in the PR. This machine probably had Developer Mode on while the branch was
   built.
3. In the chezmoi source directory:

   ```powershell
   git fetch origin
   git switch -c windows-merge origin/main
   git merge --no-ff origin/windows
   ```

   No conflicts are expected. If any appear in `dot_config/mise/**`, resolve
   them to `main`'s side. Here that is `--ours`, because you merged into a
   branch made from `main`. Stop and report any other conflict instead of
   guessing.
4. Add a separate housekeeping commit that deletes
   `dot_config/mise/.mise/locks/`. It's a stale copy of the uv sidecars, still
   holding ty 0.0.113. The lock refers only to `locks/`, and chezmoi skips
   dot-directories, so nothing reads it.

### 1.2 Skip Windows-only files on other hosts (blocker)

The branch was only ever applied on Windows. Verified on Linux: chezmoi runs a
`.ps1` script directly and fails with `exec format error`, which aborts the
apply. Today only `theme-refresh.ps1` is skipped on non-Windows hosts.

In `.chezmoiignore.tmpl`, extend the `{{- if ne .chezmoi.os "windows" }}`
block. Script entries use the target name: drop `run_`, the `once_`,
`onchange_`, `before_` and `after_` prefixes, and `.tmpl`, as the existing
entries do.

```text
05-bootstrap-windows.ps1
mise-install.ps1
setup-powershell-profile.ps1
setup-windows-terminal-settings.ps1
.config/powershell
.config/powershell/**
.config/windows-terminal
.config/windows-terminal/**
.config/mise/conf.d/30-windows.toml
.wslconfig
```

(`mise-lock-link.ps1` is deleted in 1.3.) Also skip any new Windows-only
script or target you add later in this work.

### 1.3 Remove what needs Developer Mode (blockers)

**a. Neovim theme symlink.** `dot_config/nvim/lua/plugins/symlink_theme.lua.tmpl`
comes from `main` and is not skipped on Windows. On Windows chezmoi deletes
the target first, then fails to create the symlink, and the apply errors.

- Skip `.config/nvim/lua/plugins/theme.lua` on Windows.
- Add a Windows-only regular file under a different name, for example
  `dot_config/nvim/lua/plugins/theme_windows.lua` containing
  `return require("themes.gruvbox")`, and skip it on every other host.
- The merged `themes/gruvbox.lua` already loads the Omarchy-format state file
  that `theme.ps1` writes, so theme switching still works.
- lazy.nvim's hot reload watched the symlink's target, so on Windows a running
  Neovim may need a restart after `theme set`. Note that limitation in
  `docs/windows-themes.md`.
- Check it: run `theme set <name>`, open Neovim, and confirm `:colorscheme`.

**b. The mise lock link: pilot of `MISE_CONFIG_DIR` pointing at the source
tree.**

Today `run_after_mise-lock-link.ps1.tmpl` symlinks
`~\.config\mise\mise.lock` to the source lock. Without Developer Mode it warns
and leaves no link. Interactive mise then reinstalls locked pipx tools on
every run and resolves `latest` tools without the lock.

Fix it by pointing mise at the source tree, as the install hooks and `mup`
already do for each process. This also tests a design question the owner
wants answered for every OS.

1. Add a Windows-only `run_onchange_after_windows-user-env.ps1.tmpl` that
   persists user variables without elevation, and also sets them in its own
   process:

   ```powershell
   [Environment]::SetEnvironmentVariable($name, $value, 'User')
   Set-Item "env:$name" $value
   ```

   Persist these, rendering the source path from `.chezmoi.sourceDir`:
   - `MISE_CONFIG_DIR` = `<source>\dot_config\mise`
   - the profile's `XDG_CONFIG_HOME`, `STARSHIP_CONFIG`, `ATUIN_CONFIG_DIR`,
     `EDITOR` and `VISUAL`, which GUI-launched editors also need

   Keep variables that only matter to the shell (for example `BAT_THEME` and
   `MISE_PWSH_CHPWD_WARNING`) in the profile. **Do not write PATH this way.**
   `SetEnvironmentVariable` stores it as `REG_SZ` and loses
   `REG_EXPAND_SZ` (see Phase 2.4).
2. In `dot_config/powershell/Microsoft.PowerShell_profile.ps1`, remove the
   line that forces `MISE_CONFIG_DIR` to `~\.config\mise`.
3. Delete `run_after_mise-lock-link.ps1.tmpl`. Skip `.config/mise` and
   `.config/mise/**` on Windows: once mise reads the source tree, a second
   copy in the home directory only causes confusion.
   - Don't delete existing files under `%USERPROFILE%\.config\mise`
     automatically.
   - The new hook should warn if that directory still holds a `mise.lock` or
     a `config.toml`, so the owner can review them.
4. Guard against mise writing into the source tree. With this setup,
   `mise use -g` or `mise settings set` would create
   `dot_config/mise/config.toml`, which chezmoi would then deploy to every
   host.
   - Add `dot_config/mise/config.toml` to the repo's `.gitignore`.
   - Add `.config/mise/config.toml` to `.chezmoiignore.tmpl` for all hosts.
5. Verify. Put the results in the PR, because they are the pilot findings:
   - In a **new** Windows Terminal tab: check `$env:MISE_CONFIG_DIR`, and that
     `mise config ls` lists only source-tree files plus any system config.
     Check `mise ls --current`.
   - Run a locked pipx tool twice (`ruff --version`). The second run must not
     reinstall it.
   - Start VS Code or Neovide from the Start menu and check the variable from
     inside it. New Explorer launches should see it after the hook's
     `WM_SETTINGCHANGE` broadcast. Already-running processes won't.
   - Run `mup`. The lock diff must touch only the expected entries, and the
     lock must still hold all three platforms:
     `Select-String -Path <lock> -Pattern 'platforms\.(linux-x64|macos-arm64|windows-x64)'`.
   - List which processes did **not** see the variable.
6. If the pilot fails, restore the lock-link hook as an opt-in that warns
   (the current behaviour), document the reduced behaviour, and report what
   broke.
7. Update `AGENTS.md`. Replace the sentence that says the Windows lock link
   "is a real symbolic link, which needs Developer Mode; never fall back…"
   with the new approach.

**c. Sweep.** Run `git grep -nE 'symlink_|mklink|SymbolicLink|ln -s'` and
confirm that every hit is skipped on Windows. The btop
`symlink_current.theme.tmpl` already is, because it's Omarchy-only.

### 1.4 Docs

These lines in `origin/main` still say Windows lives on a separate branch.
Line numbers may shift after the merge.

- `AGENTS.md`: 13, 68, 104. Remove the "Put native Windows changes on the
  `windows` branch" rule.
- `README.md`: 16 and 152. Add native Windows x64 to the supported platforms
  and to the Packages table.
- `docs/cold-start.md`: 12.
- `docs/package-lists/mise.md`: 89 and 122.
- `dot_local/bin/executable_mup.tmpl`: 14. The PowerShell `mup` now lives in
  the profile on `main`. Its `--platform` list must stay identical to the
  POSIX one.

Also:
- Add a **Native Windows** section to `docs/cold-start.md`. The bootstrap
  hook already points readers there, but nothing exists yet. Cover:
  - installing mise, chezmoi and winget;
  - ExecutionPolicy for `.ps1` scripts. chezmoi runs them with `pwsh` and
    falls back to `powershell`;
  - "Developer Mode is not required";
  - the first apply, which runs before any profile or user variables exist;
  - the existing ssh-agent steps.
- In `docs/shell-startup.md`, remove the stale "automated Windows
  installation… still pending".

### 1.5 Verification

On Windows (you):

```powershell
chezmoi doctor
chezmoi diff
chezmoi apply --dry-run --refresh-externals=never --verbose
chezmoi apply
```

Then:
- Open fresh sessions of **both** PowerShell 7 and Windows PowerShell 5.1.
  Check that `mise doctor` is clean apart from known warnings.
- Run `theme set <name>` and check Terminal, Rex and Neovim.
- Confirm a second `chezmoi apply` is a no-op.
- Run `python .chezmoitemplates/test_git_rewrite_policy.py`. It's the only
  test that runs on native Windows. The others call `/bin/bash`; list them in
  the PR as not run, and don't port them in this PR.

For the owner, on Omarchy, macOS and Ubuntu (you can't run these; paste them
into the PR as a checklist):

```sh
git fetch origin && git switch windows-merge
chezmoi managed | grep -iE 'ps1|powershell|windows-terminal|AppData|wslconfig|omarchy-windows|share/omarchy|30-windows|theme_windows'
# expect no output
chezmoi apply --dry-run --refresh-externals=never --verbose
# no .ps1 script may appear
```

On Omarchy, `~/.local/share/omarchy` must not appear anywhere. The Windows
themes external targets it with `exact = true`, which would delete Omarchy's
own files there.

### 1.6 Finish

- Open the PR `windows-merge` → `main`, with the summary, affected paths,
  environment record, pilot findings and both verification lists.
- Leave both the local and remote `windows` branch alone. The owner deletes
  it after merging.
- The last commit deletes this handoff file.

## Phase 2: path cleanup (follow-up PR)

Propose anything large before building it.

1. **PowerShell profile becomes a stub.**
   - Instead of copying the whole profile, write a one-line stub,
     `. "$HOME\.config\powershell\Microsoft.PowerShell_profile.ps1"`, to each
     installed edition's `$PROFILE.CurrentUserCurrentHost`.
   - Keep asking each edition for its path, as the current hook does, because
     Documents may be redirected to OneDrive.
   - Write the stub only if the file is missing or is already the stub. Back
     up any other content once, and warn.
   - Edits to the managed profile then apply with no copy step.
   - Make the hook re-run when an edition is installed later, for example by
     rendering `lookPath "pwsh"` into it.
2. **Windows Terminal moves to fragments.**
   - Profiles and colour schemes go to
     `%LOCALAPPDATA%\Microsoft\Windows Terminal\Fragments\dotfiles\*.json`,
     written as UTF-8.
   - A fragment can modify the built-in PowerShell profile through
     `"updates": "<guid>"`.
   - Fragments **cannot** carry global settings (`defaultProfile`, `theme`,
     `copyOnSelect`, startup behaviour), themes, or key bindings. Keep those
     in `settings.json`.
   - Stop overwriting it blindly: record the hash of the last copy you wrote,
     and warn instead of overwriting when the live file has changed.
   - The hook currently exits once if Terminal is absent, and never re-runs.
     Add a presence check to what it renders.
   - `theme.ps1` already writes a fragment, so avoid name collisions.
3. **A quoting helper for PowerShell.**
   - Add `.chezmoitemplates/ps-literal.tmpl`, which renders a single-quoted
     literal (`'` + `replace "'" "''"` + `'`). Use it for every rendered path
     in a `.ps1` template.
   - Fix the double-quoted, unescaped interpolations in
     `run_before_05-bootstrap-windows.ps1.tmpl` (the `MISE_CONFIG_DIR` line)
     and `run_onchange_after_setup-windows-terminal-settings.ps1.tmpl` (the
     `$source` line).
4. **PATH for GUI apps.** Add `%LOCALAPPDATA%\mise\shims` to the user PATH
   through the registry API, preserving `REG_EXPAND_SZ`
   (`GetValue(..., 'DoNotExpandEnvironmentNames')`, then `SetValue` with
   `ExpandString`). Then broadcast `WM_SETTINGCHANGE`. A no-op
   `SetEnvironmentVariable` call on any variable triggers that broadcast.
5. **Skip POSIX-only targets on Windows.** These land on Windows unused:
   - bash and zsh rc files;
   - the bash scripts in `dot_local/bin`;
   - `.config/ghostty`;
   - `.config/zed` (Windows Zed reads `%APPDATA%\Zed`; port it or skip it);
   - `dot_vim` and its plugin external (vim is deliberately not installed on
     Windows).

   Ask the owner about each one.
6. **Tests.** No test covers the `.ps1` hooks. Add tests that render each hook
   and run it against a fake mise, using Pester or Python, as
   `test_mise_install.py` does on POSIX. Make the POSIX-only tests skip cleanly
   on Windows.

## Ask the owner rather than deciding

- Which POSIX-only targets to skip on Windows (Phase 2.5).
- Whether `.wslconfig` (`networkingMode=Mirrored`) stays managed.
- Anything that would change behaviour on macOS, Omarchy or Ubuntu beyond
  skipping Windows files.

## Done when (Phase 1)

- [ ] `windows-merge` contains `origin/windows`, and its `dot_config/mise/**`
      matches `main` apart from the deleted `.mise/locks/` and the added
      `30-windows.toml`.
- [ ] A Windows apply succeeds with Developer Mode off, and a second apply is
      a no-op.
- [ ] No `.ps1` script or Windows-only target is managed on POSIX hosts.
- [ ] The repo creates no symlinks on Windows.
- [ ] Interactive mise on Windows uses the source lock (no pipx reinstall
      loop), and the pilot findings are recorded.
- [ ] Docs no longer mention a `windows` branch.
- [ ] This file is deleted.
