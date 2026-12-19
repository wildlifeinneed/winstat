#!/bin/bash
# Double-click in Finder to sync this repo with GitHub:
#   1. git pull --rebase origin main   (always)
#   2. git push origin main            (only if you have local commits)
# Used at the start (pull) and end (push) of the policy-update process.
# Output is shown here AND saved to artifacts/git_sync.log so Claude can read it.
cd "$(dirname "$0")/.." || exit 1
LOG=artifacts/git_sync.log
mkdir -p artifacts
# Remove stale lock files that Claude's sandboxed git could not delete.
rm -f .git/stale-* 2>/dev/null
(
  echo "=== git_sync $(date '+%Y-%m-%d %H:%M:%S')"
  git pull --rebase origin main
  rc=$?
  if [ $rc -eq 0 ]; then
    ahead=$(git rev-list --count origin/main..HEAD)
    if [ "$ahead" -gt 0 ]; then
      echo "--- pushing $ahead local commit(s)"
      git push origin main
      rc=$?
    else
      echo "--- nothing to push"
    fi
  fi
  git log --oneline -3
  git status -sb | head -1
  echo "=== exit $rc"
  exit $rc
) 2>&1 | tee "$LOG"
rc=${PIPESTATUS[0]}
echo
if [ "$rc" -eq 0 ]; then echo "Done. You can close this window."; else echo "Something went wrong; tell Claude."; fi
