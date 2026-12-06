#!/usr/bin/env bash
# Install the repository git hooks and align the local commit identity with the
# repository owner. The owner identity is the human owner's, never an agent's.
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

owner_name=$(git config --get owner.name || true)
owner_email=$(git config --get owner.email || true)

if [ -z "$owner_name" ] || [ -z "$owner_email" ]; then
  cat >&2 <<'EOF'
error: repository owner identity is not configured.

The commit hooks require every commit to be authored and committed by the
repository owner. Configure the human owner's identity, then re-run `make hooks`:

  git config owner.name "Owner Name"
  git config owner.email "owner@example.com"

Do not invent an identity and do not set an agent or tool identity; the hooks
reject any author or committer that does not match owner.name/owner.email.
EOF
  exit 1
fi

git config core.hooksPath .githooks
git config user.name "$owner_name"
git config user.email "$owner_email"
chmod +x .githooks/commit-msg .githooks/pre-commit

printf 'hooks installed; commits are authored as %s <%s>\n' "$owner_name" "$owner_email"
