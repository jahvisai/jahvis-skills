#!/usr/bin/env bash
# jah-parallel: run several Claude sessions on ONE project at once, safely,
# and get every piece of work back into the folder you actually open.
#
# This does NOT reinvent worktrees. `claude --worktree` already does the hard
# part: it makes an isolated copy of the repo on its own branch and refuses to
# let a session in one worktree touch another's files.
#
# It adds the four things native worktrees do not:
#   start   open N isolated sessions in one command, one per task
#   status  see every live worktree, its branch, and whether it has work in it
#   land    merge one back into main IN THE PRIMARY CHECKOUT, gate first
#   clean   remove worktrees whose work has already landed
#
# `land` is the reason this exists. Work finished in a worktree lives on a
# branch. The folder you open in your editor is the primary checkout on main, so
# until something merges, the work is invisible and looks lost. That is the
# failure this script is here to prevent.
set -uo pipefail

BOLD=$'\033[1m'; DIM=$'\033[2m'; RED=$'\033[31m'; GRN=$'\033[32m'; YEL=$'\033[33m'; OFF=$'\033[0m'
say()  { printf '%s\n' "$*"; }
ok()   { printf '%s✓%s %s\n' "$GRN" "$OFF" "$*"; }
warn() { printf '%s!%s %s\n' "$YEL" "$OFF" "$*"; }
die()  { printf '%s✗%s %s\n' "$RED" "$OFF" "$*" >&2; exit 1; }

repo_root() {
  git rev-parse --show-toplevel 2>/dev/null \
    || die "You are not inside a project folder. cd into one first, then run this again."
}

# The primary checkout, even when called from inside a worktree.
primary_root() {
  local common; common=$(git rev-parse --git-common-dir 2>/dev/null) || return 1
  [[ "$common" != /* ]] && common="$(git rev-parse --show-toplevel)/$common"
  dirname "$(cd "$common" && pwd)"
}

default_branch() {
  local p="$1" b
  b=$(git -C "$p" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null) && { echo "${b#origin/}"; return; }
  for c in main master; do
    git -C "$p" show-ref --verify --quiet "refs/heads/$c" && { echo "$c"; return; }
  done
  git -C "$p" rev-parse --abbrev-ref HEAD
}

# Run the repo's own quality gate. Returns 0 when it passes OR when the repo
# genuinely has no gate. Never merges on a FAILING gate.
run_gate() {
  local dir="$1"
  GATE_RAN=0
  if [ -f "$dir/package.json" ] && grep -q '"gate"' "$dir/package.json" 2>/dev/null; then
    GATE_RAN=1; say "  running the project's gate (npm run gate)..."
    ( cd "$dir" && npm run --silent gate ) && return 0 || return 1
  fi
  if [ -f "$dir/tsconfig.json" ]; then
    GATE_RAN=1; say "  running a type check (npx tsc --noEmit)..."
    ( cd "$dir" && npx --yes tsc --noEmit ) && return 0 || return 1
  fi
  if [ -f "$dir/tools/gate.sh" ]; then
    GATE_RAN=1; say "  running tools/gate.sh..."
    bash "$dir/tools/gate.sh" && return 0 || return 1
  fi
  warn "This project has no automated check, so nothing was verified before merging."
  return 0
}

# ---------------------------------------------------------------- start
cmd_start() {
  local root; root=$(repo_root)
  [ "$#" -ge 1 ] || die "Give me at least one task. Example:
  jah-parallel start \"fix the signup bug\" \"write the pricing page\""

  git -C "$root" rev-parse HEAD >/dev/null 2>&1 \
    || die "This project has no commits yet. Make one commit first, then worktrees will work."

  local n=$#
  say ""
  say "${BOLD}Opening $n isolated Claude sessions on $(basename "$root")${OFF}"
  say "${DIM}Each gets its own private copy of the folder, so they cannot overwrite each other.${OFF}"
  say ""

  local i=0
  for task in "$@"; do
    i=$((i + 1))
    local name; name="task$i-$(printf '%s' "$task" | tr '[:upper:]' '[:lower:]' \
      | tr -cs 'a-z0-9' '-' | cut -c1-24 | sed 's/-*$//')"
    say "  ${BOLD}$i.${OFF} $task"
    say "     worktree: $name"
    ( cd "$root" && claude --worktree "$name" "$task" ) &
    sleep 1
  done
  wait
  say ""
  ok "All $n sessions finished."
  say "Their work is on branches, NOT in your normal folder yet."
  say "Run ${BOLD}jah-parallel status${OFF} to see them, then ${BOLD}jah-parallel land <name>${OFF} for each."
}

# ---------------------------------------------------------------- status
cmd_status() {
  local root primary; root=$(repo_root); primary=$(primary_root)
  say ""
  say "${BOLD}Parallel work on $(basename "$primary")${OFF}"
  say ""
  local found=0
  while IFS= read -r line; do
    case "$line" in
      worktree\ *) wt="${line#worktree }" ;;
      branch\ *)
        br="${line#branch refs/heads/}"
        [ "$wt" = "$primary" ] && continue
        found=$((found + 1))
        dirty=$(git -C "$wt" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
        base=$(default_branch "$primary")
        ahead=$(git -C "$primary" rev-list --count "$base..$br" 2>/dev/null || echo "?")
        say "  ${BOLD}$(basename "$wt")${OFF}"
        say "     branch        : $br"
        say "     new commits   : $ahead   ${DIM}(what would land in $base)${OFF}"
        if [ "$dirty" != "0" ]; then
          say "     ${YEL}unsaved files : $dirty${OFF}  ${DIM}(commit these in that session or they are lost)${OFF}"
        fi
        say "     land it with  : jah-parallel land $(basename "$wt")"
        say ""
        ;;
    esac
  done < <(git -C "$primary" worktree list --porcelain 2>/dev/null)

  [ "$found" = "0" ] && { say "  ${DIM}No parallel sessions open. Everything is already in your main folder.${OFF}"; say ""; }
  return 0
}

# ---------------------------------------------------------------- land
cmd_land() {
  local name="${1:-}"; [ -n "$name" ] || die "Which one? Run 'jah-parallel status' to see the names."
  local primary; primary=$(primary_root)
  local base; base=$(default_branch "$primary")

  local wt=""
  while IFS= read -r line; do
    case "$line" in worktree\ *) [ "$(basename "${line#worktree }")" = "$name" ] && wt="${line#worktree }" ;; esac
  done < <(git -C "$primary" worktree list --porcelain 2>/dev/null)
  [ -n "$wt" ] || die "No parallel session called '$name'. Run 'jah-parallel status'."

  local br; br=$(git -C "$wt" rev-parse --abbrev-ref HEAD)
  say ""
  say "${BOLD}Landing '$name' into $base${OFF}"

  local dirty; dirty=$(git -C "$wt" status --porcelain | wc -l | tr -d ' ')
  [ "$dirty" != "0" ] && die "That session has $dirty uncommitted file(s).
Commit them there first, or they will NOT come across. Nothing was merged."

  if ! run_gate "$wt"; then
    die "The project's own check FAILED in that session. Nothing was merged.
Fix it in the session, commit, then run this again. This is the check doing its job."
  fi
  # Never claim a check passed when no check exists. Say what actually happened.
  if [ "$GATE_RAN" = "1" ]; then ok "checks passed"; else say "  ${DIM}(no checks to run)${OFF}"; fi

  local before; before=$(git -C "$primary" status --porcelain | wc -l | tr -d ' ')
  [ "$before" != "0" ] && warn "Your main folder has $before uncommitted file(s). They are left alone."

  git -C "$primary" checkout -q "$base" 2>/dev/null \
    || die "Could not switch your main folder to $base. Nothing was merged."

  if ! git -C "$primary" merge --no-ff -q "$br" -m "merge($name): land parallel session work"; then
    git -C "$primary" merge --abort 2>/dev/null
    die "That branch conflicts with $base. The merge was undone and nothing changed.
Open a session in your main folder and ask Claude to resolve the conflict."
  fi

  ok "merged into $base"
  if git -C "$primary" remote get-url origin >/dev/null 2>&1; then
    git -C "$primary" push -q && ok "pushed, so your other machines will get it" \
      || warn "merged locally but the push failed. Other machines will not see it yet."
  fi
  say ""
  ok "Done. The work is now in $(basename "$primary"), the folder you actually open."
  say "  Remove the leftover copy with: ${BOLD}jah-parallel clean${OFF}"
}

# ---------------------------------------------------------------- clean
cmd_clean() {
  local primary; primary=$(primary_root)
  local base; base=$(default_branch "$primary")
  say ""
  say "${BOLD}Removing parallel copies whose work already landed${OFF}"
  local removed=0 kept=0
  while IFS= read -r line; do
    case "$line" in
      worktree\ *) wt="${line#worktree }" ;;
      branch\ *)
        br="${line#branch refs/heads/}"
        [ "$wt" = "$primary" ] && continue
        local dirty ahead
        dirty=$(git -C "$wt" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
        ahead=$(git -C "$primary" rev-list --count "$base..$br" 2>/dev/null || echo 1)
        if [ "$dirty" = "0" ] && [ "$ahead" = "0" ]; then
          git -C "$primary" worktree remove --force "$wt" 2>/dev/null \
            && { ok "removed $(basename "$wt")"; removed=$((removed + 1)); }
          git -C "$primary" branch -d "$br" >/dev/null 2>&1
        else
          warn "kept $(basename "$wt"): still has work that has not landed ($ahead commit(s), $dirty unsaved)"
          kept=$((kept + 1))
        fi
        ;;
    esac
  done < <(git -C "$primary" worktree list --porcelain 2>/dev/null)
  git -C "$primary" worktree prune 2>/dev/null
  say ""
  say "  removed $removed, kept $kept"
}

usage() {
  cat <<'USAGE'

jah-parallel: run several Claude sessions on one project at the same time.

  jah-parallel start "task one" "task two" ...
      Opens one isolated Claude session per task. Each works in its own private
      copy of the folder, so they cannot overwrite each other's files.

  jah-parallel status
      Shows every open session, what it has done, and whether anything in it is
      still unsaved.

  jah-parallel land <name>
      Brings one session's work into your real folder. Runs the project's own
      checks first and refuses to merge if they fail.

  jah-parallel clean
      Deletes the leftover copies whose work has already landed. Never deletes
      one that still has work in it.

Why "land" matters: work done in a parallel session sits on a branch. The folder
you open in your editor does not show it until something merges it. That is what
land does.

USAGE
}

case "${1:-}" in
  start)  shift; cmd_start "$@" ;;
  status) cmd_status ;;
  land)   shift; cmd_land "$@" ;;
  clean)  cmd_clean ;;
  ""|-h|--help|help) usage ;;
  *) die "Unknown command '$1'. Run 'jah-parallel' with no arguments to see the options." ;;
esac
