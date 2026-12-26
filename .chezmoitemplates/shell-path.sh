# PATH, built in the interactive rc rather than in the env file.
#
# macOS runs path_helper from /etc/profile for login sh and bash, and from
# /etc/zprofile for login zsh. path_helper reorders anything an earlier stage
# prepended, so building PATH in the interactive rc preserves this order after
# either login path setup and costs nothing on Linux.
#
# Two callers include this body, and only one is the interactive rc.
# shell-env.sh also runs it when a non-interactive shell reads .zshenv, .profile
# or sshd's special .bashrc path. Keep it idempotent. The first-occurrence-wins
# rule below is what makes running it twice harmless.
#
# POSIX on purpose: the same text is included into ~/.zshrc, ~/.bashrc and
# (via shell-env.sh) ~/.zshenv and ~/.profile, so no zsh arrays and no (N-/)
# glob qualifiers.
#
# The rule is first occurrence wins, matching what `typeset -U path` gave the
# zsh-only version: the list below is built first, then whatever PATH already
# held is appended minus anything already claimed. Listing a directory here is
# therefore what fixes its position, rather than inheriting wherever /etc put
# it. That matters for Homebrew, since path_helper and /etc/paths.d entries may
# well have added its directories somewhere else already.
#
# Homebrew ranks below the user and mise directories. Do not call
# `brew shellenv` from a later stage instead. It prepends unconditionally, so it
# would land ahead of the tool paths `mise activate` adds later in the
# interactive rc and quietly shadow every mise-managed runtime.
#
# The four Homebrew opt directories ahead of /opt/homebrew/bin keep what Nix
# used to provide: GNU coreutils and awk under their plain names (ls, date,
# awk), ahead of the BSD tools in /usr/bin, and current sqlite3 and xmllint
# rather than the older copies macOS ships. Homebrew links none of these by
# default. Drop a line to fall back to the macOS command.

# $GOPATH/bin leads and is deliberately not existence-checked: the first
# `go install` creates it, and by then the shell has long since started.
__path_new="$GOPATH/bin"

# The mise shims lead, ahead of ~/.local/bin. Interactive shells do not
# depend on that order, since `mise activate` prepends the real install
# dirs later. Non-interactive shells have only the shims, and those are
# exactly the shells this order protects: a hand-installed binary dropped
# into ~/.local/bin must not outrank the version mise pins for remote SSH
# commands. ~/.local/bin keeps its own scripts.
for __dir in \
  "$XDG_DATA_HOME/mise/shims" \
  "$HOME/.local/bin" \
  "$HOME/.cargo/bin" \
  "$BUN_INSTALL/bin" \
  "$HOME/.rd/bin" \
  /opt/homebrew/opt/coreutils/libexec/gnubin \
  /opt/homebrew/opt/gawk/libexec/gnubin \
  /opt/homebrew/opt/sqlite/bin \
  /opt/homebrew/opt/libxml2/bin \
  /opt/homebrew/bin \
  /opt/homebrew/sbin; do
  [ -d "$__dir" ] || continue
  case ":$__path_new:" in
  *":$__dir:"*) ;;
  *) __path_new="$__path_new:$__dir" ;;
  esac
done

# Walk the inherited PATH by hand rather than splitting on IFS: zsh does not
# word-split unquoted parameters, so an `IFS=: for d in $PATH` loop that looks
# correct in bash silently iterates once in zsh.
__path_rest=$PATH
while [ -n "$__path_rest" ]; do
  __dir=${__path_rest%%:*}
  case "$__path_rest" in
  *:*) __path_rest=${__path_rest#*:} ;;
  *) __path_rest= ;;
  esac
  [ -n "$__dir" ] || continue
  case ":$__path_new:" in
  *":$__dir:"*) ;;
  *) __path_new="$__path_new:$__dir" ;;
  esac
done

# Lower priority than anything inherited: pixi shims should not shadow a real
# tool that is already on PATH.
for __dir in \
  "$HOME/.pixi/bin"{{ if eq .chezmoi.os "darwin" }} \
  "/Applications/Obsidian.app/Contents/MacOS"{{ end }}; do
  [ -d "$__dir" ] || continue
  case ":$__path_new:" in
  *":$__dir:"*) ;;
  *) __path_new="$__path_new:$__dir" ;;
  esac
done

PATH=$__path_new
export PATH
# Hermes Agent's installer appends its own PATH line to any startup file with no
# line that matches PATH=.*\.local/bin, which would edit the files chezmoi
# manages. This no-op matches. ~/.zprofile and ~/.bash_profile carry it too.
: 'PATH=~/.local/bin is set above'
unset __dir __path_new __path_rest

# path_helper manages MANPATH too, so it belongs here for the same reason.
case ":${MANPATH:-}:" in
*":$HOME/.local/share/man:"*) ;;
*) MANPATH="$HOME/.local/share/man:${MANPATH:-}" ;;
esac
export MANPATH
