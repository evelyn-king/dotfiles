# Environment shared by the managed shell startup files. Included verbatim into
# ~/.zshenv and the top of ~/.bashrc, so it must stay POSIX: no arrays, no zsh
# glob qualifiers.
#
# Interactive shells do NOT build PATH here; they build it in the rc file after
# any macOS login path setup. See shell-path.sh for why, and the block at the
# bottom of this file for non-interactive shells that read a managed startup
# file.

# The first of nvim, vim and vi on PATH; see ~/.local/bin/editor.
export EDITOR="$HOME/.local/bin/editor"
export VISUAL=$EDITOR

export XDG_CONFIG_HOME="$HOME/.config"
export XDG_DATA_HOME="$HOME/.local/share"
export XDG_STATE_HOME="$HOME/.local/state"

# Set here rather than behind a `go` check in the interactive rc: go comes from
# mise, which does not activate until well after PATH is built, so a guard
# there would always be false.
export GOPATH="$XDG_DATA_HOME/go"

# mise reads its declarations, the shared lock and the uv sidecars straight from
# the chezmoi source tree, the same files the apply hooks and `mup` use. A copy
# in ~/.config/mise with the lock symlinked in let interactive writes, such as
# the `mise up` that `omarchy update` runs, rewrite the shared lock from a
# different config: they dropped tools other hosts need and moved the sidecars.
# Omarchy's desktop session gets the same values from
# ~/.config/uwsm/env.d/50-dotfiles-mise. See docs/package-lists/mise.md.
export MISE_CONFIG_DIR={{ joinPath .chezmoi.sourceDir "dot_config/mise" | quote }}
{{- if includeTemplate "omarchy-detect.tmpl" . }}
# Omarchy's 1password-cli package owns `op`; see conf.d/16-1password-cli.toml.
export MISE_DISABLE_TOOLS=aqua:1password/cli
{{- end }}

# Preserve a valid inherited locale. macOS returns success from `locale
# charmap` even for an unknown name, so it must check the system's admitted
# list. glibc reports an unknown locale correctly through the charmap probe.
__locale_is_available() {
  [ -n "$1" ] || return 1
{{- if eq .chezmoi.os "darwin" }}
  locale -a 2>/dev/null | grep -Fqx -- "$1"
{{- else }}
  LC_ALL="$1" locale charmap >/dev/null 2>&1
{{- end }}
}

if ! __locale_is_available "${LANG:-}"; then
  LANG=
{{- if eq .chezmoi.os "linux" }}
  # Non-login shells do not receive /etc/profile.d/locale.sh. Prefer the host's
  # declared locale before portable fallbacks, matching Omarchy's bootstrap.
  if [ -r /etc/locale.conf ]; then
    __configured_lang=$(
      (
        unset LANG LC_ALL
        . /etc/locale.conf
        printf '%s\n' "${LANG:-}"
      ) 2>/dev/null
    )
    if __locale_is_available "$__configured_lang"; then
      LANG=$__configured_lang
    fi
    unset __configured_lang
  fi
{{- else if eq .chezmoi.os "darwin" }}
  # macOS keeps the desktop locale in global preferences rather than
  # /etc/locale.conf. Strip preference modifiers before adding the encoding.
  __configured_lang=$(defaults read -g AppleLocale 2>/dev/null || true)
  __configured_lang=${__configured_lang%%@*}
  case "$__configured_lang" in
    *.* | "") ;;
    *) __configured_lang="$__configured_lang.UTF-8" ;;
  esac
  if __locale_is_available "$__configured_lang"; then
    LANG=$__configured_lang
  fi
  unset __configured_lang
{{- end }}

  if [ -z "$LANG" ]; then
    for __locale in C.UTF-8 en_US.UTF-8 C; do
      if __locale_is_available "$__locale"; then
        LANG=$__locale
        break
      fi
    done
    unset __locale
  fi
fi
unset -f __locale_is_available
export LANG

# On macOS, replace a generic or missing TMPDIR with the native per-user
# directory, preserving deliberate custom paths.
{{ if eq .chezmoi.os "darwin" }}
case "${TMPDIR:-}" in
"" | /tmp | /tmp/ | /private/tmp | /private/tmp/)
  __darwin_tmpdir=$(getconf DARWIN_USER_TEMP_DIR 2>/dev/null)
  TMPDIR=${__darwin_tmpdir:-/tmp}
  unset __darwin_tmpdir
  ;;
esac
export TMPDIR
{{- else }}
export TMPDIR="${TMPDIR:-/tmp}"
{{- end }}

export NLTK_DATA="$XDG_DATA_HOME/nltk_data"
export BUN_INSTALL="$HOME/.bun"

# mise owns the claude version, so its built-in updater must not install a
# second copy behind mise's back. `claude doctor` already reports the updater
# as package-manager managed, but that detection is Claude's to change; this
# variable is checked before any of it, including the protection that keeps a
# native install auto-updating even with autoUpdates set to false in config.
export DISABLE_AUTOUPDATER=1

# T3 Code product analytics opt-out. The desktop app reads these from the
# shell environment at launch; DO_NOT_TRACK is the cross-tool convention and
# takes precedence over T3CODE_TELEMETRY_ENABLED.
export T3CODE_TELEMETRY_ENABLED=false
export DO_NOT_TRACK=1

export MAMBA_ROOT_PREFIX="${MAMBA_ROOT_PREFIX:-$HOME/.local/opt/micromamba}"

export JUPYTER_BIND_HOST="${JUPYTER_BIND_HOST:-127.0.0.1}"
export JUPYTER_ENV_NAME="${JUPYTER_ENV_NAME:-jupyter}"
export JUPYTER_PORT="${JUPYTER_PORT:-8888}"
export JUPYTER_REMOTE_ENV_FILE="${JUPYTER_REMOTE_ENV_FILE:-$XDG_STATE_HOME/jupyter-remote/current.env}"
{{ if eq .chezmoi.os "darwin" }}
# Apple silicon runs amd64 images under emulation rather than failing to find a
# matching manifest. Not set on Linux, where the host arch is the right default
# and forcing amd64 on an arm box would emulate for no reason.
export DOCKER_DEFAULT_PLATFORM=linux/amd64
{{- end }}

# --- omarchy environment ----------------------------------------------------

# Omarchy's env-bootstrap exports OMARCHY_PATH and appends the mise shims and
# ~/.local/bin to PATH. Omarchy sources it from ~/.bashrc, which this repo
# replaces wholesale, so without this it is lost for zsh and for remote bash
# commands that sshd starts through .bashrc. Its own comment calls it "needed
# even for non-interactive shells".
#
# Sourcing it here rather than from ~/.bashrc also hands zsh the variable,
# which Omarchy's bash-only rc chain never did. Roots and their order match
# .chezmoitemplates/omarchy-detect.tmpl; first hit wins. Whatever it appends to
# PATH is reordered by shell-path.sh below, whose first-occurrence-wins rule
# puts the mise shims back in front.
for __dir in \
  "${OMARCHY_PATH:-}" \
  /usr/share/omarchy \
  "$HOME/.local/share/omarchy"; do
  if [ -r "$__dir/default/bash/env-bootstrap" ]; then
    . "$__dir/default/bash/env-bootstrap"
    break
  fi
done
unset __dir

# --- PATH for non-interactive shells ---------------------------------------

# Interactive shells skip this. They build PATH in ~/.zshrc or ~/.bashrc after
# any macOS login path setup has finished.
#
# zsh reads ~/.zshenv for every invocation, and sshd makes remote bash commands
# read ~/.bashrc. Without this block those commands inherit whatever bare PATH
# their parent handed over: no ~/.local/bin, no Homebrew, no ~/.cargo/bin.
# That is what made
# `ssh host jupyter-remote-lab` fail with "command not found" while the same
# command worked interactively. Cron, launchd, systemd units and directly
# executed Git hooks do not read these files and must set their own PATH.
#
# Nothing reorders PATH after this point in a non-interactive shell, so building
# it here is safe. The body is idempotent, first occurrence wins, so an
# interactive shell that somehow reached both copies still ends up with the same
# order.
case $- in
*i*) ;;
*)
{{ template "shell-path.sh" . }}
;;
esac

# --- local overrides --------------------------------------------------------

# Machine-local escape hatch. Nothing in this repo creates or manages this
# file. It runs after the shared defaults in every shell that reads a managed
# startup file, so per-machine environment values also reach remote commands.
[ -f "$XDG_CONFIG_HOME/shell/extras.sh" ] && . "$XDG_CONFIG_HOME/shell/extras.sh"
