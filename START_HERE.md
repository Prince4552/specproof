# SpecProof: start here

**Kaya AI Grand Challenge · Track 03 (Vertical Agents) · Students division**

SpecProof is a set of specialist agents that Kaya's procurement agent, Amber, calls over MCP. They turn a construction spec into checkable requirements, prove whether a vendor submittal meets them (citing both documents), re-check resubmittals, find verified equivalents when equipment fails the spec or arrives too late, compare vendors technically and draft the review.

This kit is the plan and the rulebook. **Claude Code does the building, testing and GitHub work. You do the few things that need a person**: accounts, a handful of downloads, engineering sign-offs, the video and the submission.

## 1. What's in the kit

| File | Purpose | Read by |
|---|---|---|
| `START_HERE.md` | This guide: setup, manual steps, checkpoints, submission checklist | You |
| `CLAUDE.md` | Rules and workflow Claude Code follows every session | Claude Code |
| `docs/BUILD_PLAN.md` | Milestones M0–M12: tasks, checks, lanes, clock, cut list | Both |
| `docs/PRD.md` | Problem, users, requirements, success metrics | Both, judges |
| `docs/ARCHITECTURE.md` | How it works inside (algorithms, confidence, stamps, schedule math) | Claude Code, judges |
| `docs/CONTRACTS.md` | Data formats and the MCP tool API | Claude Code, Amber |
| `docs/EVALUATION.md` | How accuracy is measured and reported honestly | Both, judges |
| `docs/DATASET.md` | Sources, Project Alpha, synthetic data, labeling protocol | Both, judges |
| `docs/GITHUB_WORKFLOW.md` | Branches, commits, PRs, CI, tags, releases, automation | Claude Code |
| `docs/ROADMAP.md` | Future scope, ranked, for spare time and the finale | Both, judges |
| `docs/DEMO_AND_PITCH.md` | Video script, deck outline, Devpost text, finale Q&A | You |
| `docs/STATUS.md` | Live progress log Claude Code keeps current | Both |
| `docs/adr/` | Architecture decision records | Claude Code, judges |
| `src/specproof/contracts/` | The data contracts as tested code (24 tests pass) | Claude Code |
| `.claude/` | Permission rules, slash commands, independent reviewer subagent | Claude Code |
| `scripts/` | GitHub bootstrap, secret scan | Claude Code |
| `data/sources.yaml` | Every public document used, with URLs | Both |
| `config/` | Model routing and verified API prices | Claude Code |
| `projects/alpha/` | The fictional "Project Alpha" data center job | Both |

## 2. Before you start (about 40 minutes)

### 2.1 Team and deadline
- [ ] 2–4 members, **all students** (one working professional moves the whole team to the Professional division).
- [ ] Everyone registered on Devpost and joined to the team.
- [ ] The exact Devpost deadline, hour and time zone: `________________`
- [ ] Names and colleges for the submission form.
- [ ] Roles: one **integrator**, lanes A–D (see §4).

### 2.2 Install on every laptop that runs Claude Code

| Tool | Check | Notes |
|---|---|---|
| Git | `git --version` | Windows: install Git for Windows and use Git Bash for every command here |
| GitHub CLI | `gh --version` | from cli.github.com |
| uv | `uv --version` | from docs.astral.sh/uv, then `uv python install 3.12` |
| Claude Code | `claude --version` | update to the latest release |
| Docker (optional) | `docker --version` | container demo only |
| Node 20+ (optional) | `node -v` | MCP Inspector and deck export |

### 2.3 Accounts and keys
- [ ] `gh auth login` (GitHub.com → HTTPS → log in with a browser), then `gh auth status`.
- [ ] `git config --global user.name "Your Name"` and `git config --global user.email "you@example.com"`.
- [ ] An Anthropic API key from platform.claude.com. The API has no free tier (the minimum credit purchase is $5), but Max, Ultra and Team plans include monthly API credits you can claim. Budget **$15–30** for the build and evals. SpecProof meters every call and stops at the per-run cap you set in `.env`.
- [ ] `cp .env.example .env`, then fill in the key and paths. Never commit `.env` (a git hook blocks it).

Prices used by the cost meter (checked 7 Dec 2026 on platform.claude.com): Sonnet 5.5 $2 / $10 per million input/output tokens; Haiku 5.5 $0.10 / $0.50 for prompts up to 100k tokens. They live in `config/pricing.yaml`.

### 2.4 One shared folder for data and the LLM cache
Parallel sessions share downloads and cached model responses through a folder outside the repo:
```bash
mkdir -p ~/specproof-shared/data ~/specproof-shared/var
```
Put the absolute paths in `.env` as `SPECPROOF_DATA_DIR` and `SPECPROOF_VAR_DIR`.

## 3. Kick off Claude Code
```bash
cd specproof
git init -b main
claude --permission-mode auto        # or --permission-mode acceptEdits if auto isn't available to you
```
Accept the workspace-trust dialog (it lists the permission rules from `.claude/settings.json`). Then paste:

> Read CLAUDE.md, START_HERE.md, docs/STATUS.md and docs/BUILD_PLAN.md. Run /milestone M0. When M0 is done, run /milestone M1. Then stop and tell me we're ready for parallel lanes.

M0 creates a **private** GitHub repo and pushes. From then on, every task is committed and pushed as it's finished, and every milestone becomes a pull request with CI, merged and tagged. You can watch progress on GitHub (commits, PRs, issues, tags) and in `docs/STATUS.md`.

## 4. Run lanes in parallel (recommended)
After M1 merges (about 2 hours in), open one terminal per lane, on different laptops or one laptop:
```bash
claude --worktree lane-a    # then type: /milestone M2   (later: /milestone M4)
claude --worktree lane-b    # then type: /milestone M3   (later: /milestone M5, then /milestone M9b)
claude --worktree lane-c    # then type: /milestone M6   (later: /milestone M7)
claude --worktree lane-d    # then type: /milestone M8   (later: /milestone M9a)
```
The **integrator** stays in the main checkout, merges PRs in dependency order (see the diagram in BUILD_PLAN) and runs `/demo-check` on `main` after each merge. `.worktreeinclude` copies your `.env` into each worktree.

- **Two people:** lanes B and D on one laptop, A and C on the other.
- **Solo:** two terminals (B and C), and follow "Solo or two-person order" in BUILD_PLAN.
- **Overnight:** before you sleep, give each lane a bounded instruction: *"Finish the remaining tasks of M5. Push after each task. Do not start a new milestone. Write blockers in docs/STATUS.md."* Its work lands on its branch, never directly on `main`.
- **Fresh session or confusion:** `/clear`, then *"Read docs/STATUS.md and continue /milestone M5 from the first unticked task."*

## 5. Who does what

| Claude Code | You |
|---|---|
| Writes all code, tests, prompts, configs, CI, Dockerfile and docs | Install tools, log in to GitHub, buy or claim API credit |
| Creates the GitHub repo, labels, milestones and issues; pushes every task; PR + CI + merge + tag per milestone | Pick the repo name; approve making it public at the end |
| Downloads every public document it can (`specproof fetch-data`) | Save the few files sites block (§6) |
| Drafts the Project Alpha choices for the spec's bracketed options | Approve or edit them (15 min) |
| Extracts requirements and proposes the gold set | Accept/edit/reject them in `specproof review-reqs` (45–60 min) |
| Pre-labels real datasheets with evidence quotes | Two of you verify the labels (45–60 min) |
| Generates synthetic submittals with seeded faults (labels automatic) | Read 10 findings for engineering sense (15 min) |
| Runs evals, baseline, ablations, calibration; writes results tables | Give the go-ahead for the one-time held-out run |
| Drafts the deck (Marp), video script, Devpost text, README | Record and edit the video, polish the deck, submit on Devpost |

## 6. Manual downloads (only what scripts can't fetch)
In M6, Claude Code runs `specproof fetch-data` over `data/sources.yaml` and prints a table of `OK` / `FAILED`. For each failed item:
1. Open its URL in a browser (fallback URLs are listed too).
2. Save the PDF to `$SPECPROOF_DATA_DIR/raw/manual/` using the `filename` shown in the table. For HTML product pages, use the browser's Print → Save as PDF.
3. Tell Claude Code: "manual files are in". It runs `specproof register-manual` to hash and record them.

Always manual, for the held-out test: **one more 2–3 MW standby diesel generator spec sheet** (Cummins, Kohler or mtu; your pick), saved as `GEN-B.pdf`, with its URL pasted into the `GEN-B` entry of `data/sources.yaml`.

## 7. Clock
See "Suggested clock" in `docs/BUILD_PLAN.md`. In short: M0+M1 by 19:45, engine and data overnight, first full demo by 13:00, hardening by 16:00, final eval and v1.0.0 by 17:00, video and deck by 21:00, submitted by 22:00.

## 8. When Claude Code stops for you

| When | What you do | Time |
|---|---|---|
| M0 | confirm the repo name; it stays private | 1 min |
| M3 | run `uv run specproof llm-smoke` once with the real key | 2 min |
| M6 | download FAILED files (§6) | 15 min |
| M6 | approve Project Alpha spec choices (`projects/alpha/spec_overrides.yaml`) | 15 min |
| M6 | review gold requirements (`specproof review-reqs`) | 45–60 min |
| M6/M7 | verify real-document labels, two people | 45–60 min |
| M7 | read 10 random findings in `ERRORS.md` | 15 min |
| M11 | go-ahead for the held-out run; approve the GitHub release | 5 min |
| M12 | video, deck, approve making the repo public, submit | 3 h |

## 9. Submission checklist
- [ ] `main` green; tag `v1.0.0`; GitHub release with the eval report attached
- [ ] Fresh clone → `uv sync && uv run specproof demo --replay` works with **no API key**
- [ ] README has setup, MCP config, models + cost + latency, results table, data sources, limitations
- [ ] Video ≤ 5 min, uploaded unlisted, link tested in a private window
- [ ] Deck, 8–10 slides, exported to PDF
- [ ] Repo made public (you approved it) and checked while logged out
- [ ] Devpost: Track 03 + the challenge, Students division, repo link, video, deck, every member's name and college
- [ ] Submitted at least 1 hour before the deadline

## 10. If something goes wrong
- **Rate limits or API errors:** set `SPECPROOF_CONCURRENCY=3`; route `extract_strong` to Haiku in `config/models.yaml` for development runs.
- **A datasheet won't parse:** use another document from `data/sources.yaml`; scanned PDFs are a known limit.
- **Behind schedule:** apply the cut list at the end of BUILD_PLAN. Never cut the eval, quote verification, coverage or the keyless demo.
- **A worktree session lost the API key:** check `.env` exists in the main checkout and `.worktreeinclude` lists it, then start a new worktree session.
- **CI fails only on GitHub:** `gh run view --log-failed`, fix on the branch, push.
- **Budget alarm:** the cost meter stops at `SPECPROOF_MAX_USD_PER_RUN`; read `var/runs/<run_id>/audit.jsonl` for which prompt spent it.
