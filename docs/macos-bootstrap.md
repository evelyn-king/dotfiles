# Set up a new Mac

This page takes a new Apple Silicon Mac from first login to a fully applied
setup, top to bottom. Most of the time goes to downloads, Xcode above all.

It is written for a new or freshly erased Mac. If the Mac already has
applications installed, read
[adopt existing applications](package-lists/macos.md#adopt-existing-applications)
before step 4. If it ran the old nix-darwin flake, follow
[migrate from nix-darwin](package-lists/macos.md#migrate-from-nix-darwin)
instead of this page.

## Before you start

- An Apple Silicon Mac, signed in as the primary account `evelyn`, with
  admin rights and an internet connection.
- The Apple Account that owns the App Store apps in `homebrew/Brewfile`.
- Access to GitHub settings, to register the new SSH key.
- Optional: the GPG secret key backup, if this Mac will sign commits.

Use the built-in Terminal app until step 4 installs Ghostty.

## 1. Sign in and install the Command Line Tools

Do the manual sign-ins first, so later steps can run without stopping.

1. Open the App Store app and sign in with the account that owns the
   Brewfile's App Store apps. `mas signin` does not work on current macOS, and
   step 4 cannot install those apps without this sign-in.
2. In Terminal, confirm the machine and install the Command Line Tools:

   ```bash
   test "$(uname -m)" = arm64 && test "$(id -un)" = evelyn && echo ok
   xcode-select --install
   ```

   Accept the dialog and wait for the installation to finish. It provides
   `git`, `cc` and the linker that the rest of this setup uses.

## 2. Install Homebrew and chezmoi

```bash
/bin/bash -c "$(curl -fsSL \
  https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"
brew install chezmoi
```

The installer ends by suggesting that you add `brew shellenv` to
`~/.zprofile`. **Skip that step.** This repo manages `~/.zprofile` and sets up
the Homebrew paths itself. The `export` above covers only this terminal
session.

## 3. Pull and apply the dotfiles

```bash
chezmoi init https://github.com/evelyn-king/dotfiles.git
chezmoi apply --dry-run --refresh-externals=never
chezmoi apply
```

`init` clones the repo to `~/.local/share/chezmoi` and does not apply it yet.
The dry run shows what the apply would change. The apply then:

- writes the dotfiles into your home folder,
- installs the pinned mise release into `~/.local/bin`, along with every
  runtime and CLI tool it manages,
- installs `brew-switch` and `dotfiles-doctor` into `~/.local/bin`.

## 4. Install everything in the Brewfile

```bash
"$HOME/.local/bin/brew-switch"
sudo xcodebuild -license accept
chezmoi apply
```

`brew-switch` installs every formula, cask and App Store app declared in
`homebrew/Brewfile`. It then removes any Homebrew package the Brewfile does not
declare. Xcode is one of those App Store apps, a multi-gigabyte download, so
this step takes a while. It may ask for your password when a cask runs a
`.pkg` installer.

Accept the Xcode license before going on. Until you do, commands that go
through Xcode's developer tools stop with a license error.

Run the second `chezmoi apply` afterwards. Some templates resolve tool paths
when they render, so they come out right only after the tools exist.

Quit Terminal and open **Ghostty**. From here on, every command runs in a
shell that uses the managed configuration.

## 5. First-launch approvals

macOS needs a person to approve a few things once:

- **AeroSpace:** open it, then in System Settings go to Privacy & Security >
  Accessibility, turn AeroSpace on, and restart it. The managed configuration
  starts it at every login after that.
- **Everything else:** open the other installed apps that need an account
  sign-in or a permission prompt, for example 1Password.

## 6. Create an SSH key and switch the source to SSH

Each Mac gets its own key, so you can revoke a lost Mac without touching any
other machine. Keep the filename `id_ed25519`, because shell startup loads
exactly that name.

```bash
ssh-keygen -t ed25519 -C "$(id -un)@$(hostname -s)"
ssh-add --apple-use-keychain ~/.ssh/id_ed25519
pbcopy < ~/.ssh/id_ed25519.pub
```

Paste the key into GitHub (Settings > SSH and GPG keys), then check it and
point the dotfiles clone at the SSH remote, so you can push from this Mac:

```bash
ssh -T git@github.com
git -C "$(chezmoi source-path)" remote set-url origin git@github.com:evelyn-king/dotfiles.git
git -C "$(chezmoi source-path)" fetch
```

[Cold start: SSH keys](cold-start.md#ssh-keys) explains how shell startup
chooses an SSH agent.

## 7. Commit signing (optional)

Commits are unsigned until you turn signing on. To sign them, restore the GPG
secret key from its backup and follow
[Cold start: Git commit signing](cold-start.md#git-commit-signing). For a GUI
passphrase prompt in place of the terminal one, see the `pinentry-mac` note at
the end of [the macOS package list](package-lists/macos.md#migrate-from-nix-darwin).

## 8. Check that everything converged

Apply once more, then run the checks:

```bash
chezmoi apply
chezmoi status --exclude=scripts
chezmoi diff --exclude=scripts
chezmoi apply --dry-run --refresh-externals=never
dotfiles-doctor
mise doctor
brew list --cask
aerospace list-workspaces --all
zsh -ic 'bindkey -lL main; printf "KEYTIMEOUT=%s\n" "$KEYTIMEOUT"'
```

You should see:

- no output from `chezmoi status` and `chezmoi diff`. Excluding scripts skips
  the hooks that run on every apply. The dry run should succeed,
- an `OK` for each `dotfiles-doctor` check. Fix any `WARN`, and read any `SKIP`
  to see which check could not run,
- no problems reported by `mise doctor`,
- a list of workspaces from AeroSpace, which means it is running,
- `bindkey -A viins main` and `KEYTIMEOUT=2` from the last command, which mean
  zsh started with the managed vi keymap.

If this Mac will run notebooks, build the [Jupyter environments](jupyter.md)
next.

## Keeping the Mac up to date

| When | Run |
| --- | --- |
| The repo changed on another machine | `chezmoi update` (pulls and applies) |
| `homebrew/Brewfile` changed, or for routine upgrades | `brew-switch` |
| To move the tools mise floats at `latest` | `mup`, then commit the lock change |
| `.chezmoi.toml.tmpl` changed | `chezmoi init`, then `chezmoi apply` |

To keep a package installed with Homebrew, add it to the Brewfile first.
Otherwise the next `brew-switch` removes it. Declare runtimes and CLI tools in
`dot_config/mise/conf.d/`, not the Brewfile. See
[mise tools](package-lists/mise.md).

## If something goes wrong

- **An App Store app fails to install:** the App Store app is not signed in, or
  it is signed in with an account that does not own the app. Sign in, then run
  `brew-switch` again.
- **A cask stops because the app already exists:** the app was installed
  outside Homebrew. Follow
  [adopt existing applications](package-lists/macos.md#adopt-existing-applications).
- **Commands are missing in a new shell:** make sure nothing added
  `brew shellenv` to a startup file, then open a new Ghostty window.
  [shell-startup.md](shell-startup.md) explains how the shell builds PATH.
- **The mise hook reports that `config.toml` exists:** something ran
  `mise use -g`. Move what you want to keep into `dot_config/mise/conf.d/`,
  delete the file, and apply again.

This procedure has not yet been run end to end on a fresh Mac since the move
from nix-darwin to the Brewfile. Note anything that differs, and update this
page and the "Not yet validated" list in [cold-start.md](cold-start.md).
