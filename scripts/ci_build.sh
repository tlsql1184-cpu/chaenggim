#!/usr/bin/env bash
# CI build: derive the public GitHub Pages URL from GITHUB_REPOSITORY (owner/repo) and build site/.
set -euo pipefail

OWNER="${GITHUB_REPOSITORY%%/*}"
REPO="${GITHUB_REPOSITORY##*/}"
python3 scripts/build_site.py \
  --site-url "https://${OWNER}.github.io/${REPO}" \
  --repo-url "https://github.com/${OWNER}/${REPO}"
