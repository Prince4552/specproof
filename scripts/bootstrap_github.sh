#!/usr/bin/env bash
# Create the private GitHub repo for SpecProof, then labels, milestones and one tracking issue per
# milestone. Safe to re-run: existing items are skipped.
#
# Usage: bash scripts/bootstrap_github.sh [repo-name]
# Needs: git, gh (authenticated: `gh auth login`), run from the repository root.
# Visibility is always private here. Making the repo public is a human decision at submission time.
set -euo pipefail

REPO_NAME="${1:-${GITHUB_REPO_NAME:-specproof}}"
DESCRIPTION="SpecProof: proof-carrying spec compliance agents for long-lead data-center equipment (MCP specialists for Kaya's Amber). Kaya AI Grand Challenge 2026, Track 03."
TOPICS="mcp,ai-agents,construction,procurement,submittals,data-center,kaya-ai-hackathon"

say() { printf '\n==> %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

command -v git >/dev/null || die "git not found"
command -v gh >/dev/null || die "GitHub CLI (gh) not found: https://cli.github.com"
gh auth status >/dev/null 2>&1 || die "gh is not logged in. Run: gh auth login"
[ -f CLAUDE.md ] || die "run this from the repository root (CLAUDE.md not found)"

say "Git repository"
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init -b main
fi
git config core.hooksPath .githooks
if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
  git add -A
  git commit -m "chore: initial SpecProof kit (M0-T4)"
fi
current_branch="$(git rev-parse --abbrev-ref HEAD)"
[ "$current_branch" = "main" ] || die "expected to be on main, found $current_branch"

say "GitHub repository (private)"
if git remote get-url origin >/dev/null 2>&1; then
  echo "origin already set: $(git remote get-url origin)"
  git push -u origin main
else
  gh repo create "$REPO_NAME" --private --source=. --remote=origin --push --description "$DESCRIPTION"
fi
REPO_SLUG="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
echo "repo: $REPO_SLUG ($(gh repo view --json visibility --jq .visibility))"
gh repo edit "$REPO_SLUG" --add-topic "$TOPICS" >/dev/null || echo "(topics skipped)"

say "Labels"
label() { gh label create "$1" --color "$2" --description "$3" --force >/dev/null && echo "label: $1"; }
label "milestone"     "5319e7" "Milestone tracking issue"
label "lane:A"        "1d76db" "Lane A: documents (ingest, SpecReader)"
label "lane:B"        "0e8a16" "Lane B: engine (LLM layer, SubmittalCheck, BackCheck, ReviewDraft)"
label "lane:C"        "fbca04" "Lane C: data and evaluation"
label "lane:D"        "d93f0b" "Lane D: product surface (MCP, reports, OrEqual, VendorMatrix)"
label "lane:all"      "c5def5" "Integrator or all lanes"
label "type:feature"  "a2eeef" "New capability"
label "type:bug"      "d73a4a" "Something is wrong"
label "type:docs"     "0075ca" "Documentation"
label "type:eval"     "bfd4f2" "Evaluation and data"
label "type:chore"    "ededed" "Tooling and maintenance"
label "priority:P0"   "b60205" "Needed for the submission"
label "priority:P1"   "fef2c0" "Nice to have"
label "human-needed"  "e99695" "Waiting on a human decision or action"

say "Milestones and tracking issues"
existing_ms="$(gh api "repos/$REPO_SLUG/milestones?state=all&per_page=100" --jq '.[].title' || true)"

# title|lane label|description
MILESTONES=(
  "M0: Bootstrap and GitHub automation|lane:all|Repo, labels, milestones, issues, secret hook, CI."
  "M1: Contracts freeze|lane:all|Review, complete and freeze contracts; schemas; config, store, errors."
  "M2: Ingestion and evidence|lane:A|PDF/DOCX parsing, spec paragraphs, tables, quote locator, renders, security scan."
  "M3: LLM layer|lane:B|Providers, routing, record/replay, cost, budget, audit, prompts, FakeLLM."
  "M4: SpecReader|lane:A|Spec section to verified atomic requirements with ambiguity flags."
  "M5: SubmittalCheck core|lane:B|Retrieve, extract, verify, units, compare, judge, missing, confidence, stamp, schedule."
  "M6: Data, Project Alpha and synthetic generator|lane:C|Fetch data, overrides, smoke set, generator, mutations, gold sets, labels."
  "M7: Evaluation harness|lane:C|Metrics, baseline, ablations, calibration, reports, held-out guard."
  "M8: MCP server, demo and reports|lane:D|MCP tools, HTML report, keyless demo, MCP smoke, Amber conductor."
  "M9a: OrEqual and VendorMatrix|lane:D|Catalog, equivalents, substitution draft, vendor matrix, entity guard."
  "M9b: BackCheck and ReviewDraft|lane:B|Resubmittal diff and review transmittal draft."
  "M10: Hardening and enterprise polish|lane:all|Docker, CI, security, performance, docs, replay fixtures."
  "M11: Final evaluation and v1.0.0|lane:all|Final evals, held-out run, release."
  "M12: Submission|lane:all|Deck, video script, Devpost text, visibility, submission."
)

for entry in "${MILESTONES[@]}"; do
  IFS='|' read -r title lane desc <<<"$entry"
  if grep -Fxq "$title" <<<"$existing_ms"; then
    echo "milestone exists: $title"
  else
    gh api "repos/$REPO_SLUG/milestones" -f title="$title" -f description="$desc" >/dev/null
    echo "milestone created: $title"
  fi
  id="${title%%:*}"
  found="$(gh issue list --repo "$REPO_SLUG" --state all --search "in:title \"$id:\"" --json title --jq '.[].title' || true)"
  if grep -Fxq "$title" <<<"$found"; then
    echo "issue exists: $title"
  else
    body="Tracking issue for **$title**.

$desc

Tasks, dependencies and \"Done when\" checks: \`docs/BUILD_PLAN.md\`, section \`$id\`.
Closed by the milestone pull request (\`Closes #<this issue>\`)."
    gh issue create --repo "$REPO_SLUG" --title "$title" --body "$body" \
      --label milestone --label "$lane" --label "priority:P0" --milestone "$title" >/dev/null
    echo "issue created: $title"
  fi
done

say "Done"
echo "Repo:   https://github.com/$REPO_SLUG (private)"
echo "Issues: gh issue list --repo $REPO_SLUG"
