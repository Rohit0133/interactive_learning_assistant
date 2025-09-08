#!/bin/bash
# Helper script to initialize repo and push to GitHub
if [ -z "$1" ]; then
  echo "Usage: ./git_push.sh <git_repo_url>"
  exit 1
fi
REPO_URL=$1
git init
git add .
git commit -m "Initial commit: Interactive Learning Assistant"
git branch -M main
git remote add origin "$REPO_URL"
git push -u origin main
echo "Pushed to $REPO_URL"
