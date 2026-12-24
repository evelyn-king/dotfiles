# NixOS package ownership

This repo supports headless NixOS hosts on x86_64. Each host's own NixOS
configuration declares its system packages, login shell and services. Chezmoi
applies the configs and mise installs the shared versioned tools, as on every
other host. No hook here changes the NixOS system.

The NixOS configuration has to provide:

- `chezmoi`, `git`, `curl` and `zsh`, with zsh as the login shell.
- `programs.nix-ld.enable = true`, so mise and its prebuilt tools can run.
- A C compiler, for Rust linking and Neovim's parsers.
- The native terminal tools that [Ubuntu packages](ubuntu-linux.md) gets from APT.

mise turns on `all_compile` by default on NixOS. The lock covers prebuilt
artifacts only, so `10-dotfiles.toml` turns it off. Without that, Python fails to
install and takes every pipx tool and gcloud with it.

Chezmoi skips the same desktop configs as on Ubuntu.
