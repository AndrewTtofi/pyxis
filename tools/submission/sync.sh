#!/usr/bin/env bash
# Builds the submission copy for the organisers' repository from this repo and pushes it.
#
#   tools/submission/sync.sh            # rebuild + check, no push
#   tools/submission/sync.sh --push     # rebuild + check + push to the organisers' repo
#
# It copies main as pushed to GitHub (SUBMISSION_SOURCE / SUBMISSION_BRANCH to change). On a fresh clone
# (this checkout is never touched):
#   - drops the pitch materials and the local tooling listed in drop-paths.txt, from every commit;
#   - rewrites repo links and a few file references (replace-text.txt);
#   - cleans commit messages (message.py).
# The rewrite is deterministic, so unchanged history keeps the same commit ids and each push is a fast-forward.
# Needs git-filter-repo (brew install git-filter-repo).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${SUBMISSION_SOURCE:-$(git -C "$HERE" remote get-url origin)}"   # what is pushed, not local work
BRANCH="${SUBMISSION_BRANCH:-main}"
TARGET="${SUBMISSION_REMOTE:-https://github.com/BoC-Fintech-Hackathon-7-0/tid-47.git}"
WORK="${SUBMISSION_WORKDIR:-${TMPDIR:-/tmp}/pyxis-submission}"

rm -rf "$WORK"
git clone -q --single-branch --branch "$BRANCH" "$SRC" "$WORK"
cd "$WORK"
git filter-repo --force --quiet \
  --invert-paths --paths-from-file "$HERE/drop-paths.txt" \
  --replace-text "$HERE/replace-text.txt" \
  --message-callback "$(cat "$HERE/message.py")"
git remote remove origin 2>/dev/null || true

# Checks: nothing from the drop list, no tool credits anywhere.
fail=0
if git log --format=%B | grep -qiE "co-authored-by|claude-session|claude\.ai/code|generated with"; then
  echo "FAIL: credit lines left in commit messages"; fail=1; fi
if git grep -qiE "claude code|claude\.ai/code|co-authored-by|claude-session|worktree-agent|CLAUDE\.md|\.claude/" HEAD; then
  echo "FAIL: tool references left in files:"; git grep -niE "claude code|claude\.ai/code|co-authored-by|claude-session|worktree-agent|CLAUDE\.md|\.claude/" HEAD | head; fail=1; fi
while read -r p; do
  [ -z "$p" ] && continue
  if [ -n "$(git log --format=%H -1 -- "$p")" ]; then echo "FAIL: $p is still in history"; fail=1; fi
done < "$HERE/drop-paths.txt"
[ "$fail" = 0 ] || exit 1
echo "ok: $(git rev-list --count HEAD) commits, head $(git rev-parse --short HEAD), in $WORK"

if [ "${1:-}" = "--push" ]; then
  git push "$TARGET" "HEAD:refs/heads/main"
fi
