#!/usr/bin/env bash
# When bringing main into a topic, check the topic and any merge resolutions
# against incoming main. In every other case check the index against HEAD
# (or the empty tree before the first commit, as git diff --cached does).
set -eu
branch=$(git branch --show-current)
merge_file=$(git rev-parse --git-path MERGE_HEAD)
if [[ -n "$branch" && "$branch" != main && -f "$merge_file" ]]; then
    incoming=$(cat "$merge_file")
    # An octopus merge has no single incoming baseline.
    if [[ "$incoming" != *$'\n'* ]]; then
        for main in refs/remotes/origin/main refs/heads/main; do
            if git show-ref --verify --quiet "$main" &&
               git merge-base --is-ancestor "$incoming" "$main"; then
                exec git diff --cached --name-only --diff-filter=ACM "$incoming" --
            fi
        done
    fi
fi
exec git diff --cached --name-only --diff-filter=ACM
