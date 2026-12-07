# SpecProof: start here (beginner guide, free version)

You don't write code. Claude Code (on your Claude Enterprise plan) builds everything overnight. The AI model inside the product runs **free on your own laptop** through Ollama: no API keys, no payments, no Gemini.

Total hands-on time tonight: **about 40 minutes**, mostly waiting for downloads.

---

## PART A. Tonight, before you sleep (in this order)

### A1. Check two rules on Devpost (2 min)
- Deadline: **8 Dec 2026, 11:59 pm IST**.
- Teams must have **2–4 members, all students**. Make sure at least one teammate is registered with you.

### A2. Check your laptop's RAM (1 min)
- Windows: Settings → System → About → "Installed RAM".
- Mac: Apple menu → About This Mac → "Memory".

Remember the number: **16 GB or more** → you'll use `qwen3:8b`. **8 GB** → `qwen3:4b`.

### A3. Install five free programs (15–25 min)

**Windows**
1. **Git for Windows** (gives you the "Git Bash" terminal): https://git-scm.com/downloads/win. Run the installer and keep the default options.
2. **GitHub CLI** (lets Claude Code upload to GitHub): https://cli.github.com. Download and run the Windows installer.
3. **Ollama** (runs the free AI model on your laptop): https://ollama.com/download. Install it; it starts by itself.
4. **uv** (runs the Python project) and **Claude Code** (the builder): open **PowerShell** (Start menu → type "PowerShell") and paste these two lines, one at a time:
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
irm https://claude.ai/install.ps1 | iex
```

**Mac**
1. **Git**: open Terminal and run `git --version`. If it offers to install developer tools, accept.
2. **GitHub CLI**: https://cli.github.com, download the macOS installer.
3. **Ollama**: https://ollama.com/download.
4. **uv** and **Claude Code**: paste these two lines in Terminal, one at a time:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash
```

Then **close every terminal window and open a new one**, so the new programs are found. Check with `claude --version`, `uv --version`, `gh --version` and `ollama --version`: each should print a version number.

### A4. Open the right terminal in the project folder (2 min)
1. Unzip `specproof-kit-v2.zip` somewhere easy, e.g. `Documents`. You get a folder named `specproof`.
2. Windows: open the `specproof` folder in File Explorer → right-click on empty space → **Open Git Bash here** (Windows 11: click "Show more options" first).
   Mac: open Terminal, type `cd ` (with a space), drag the `specproof` folder into the window, press Enter.

Every command below goes into this window. Paste one line at a time and press Enter.

### A5. Log in to GitHub and set your name (3 min)
```bash
gh auth login
```
Choose: **GitHub.com** → **HTTPS** → **Yes** (authenticate Git) → **Login with a web browser**. Copy the code it shows, press Enter, paste the code in the browser, approve.

Then (use your real name and the email of your GitHub account):
```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

### A6. Download the free AI model (5–15 min, depends on internet)
```bash
ollama pull qwen3:8b
```
(Use `ollama pull qwen3:4b` instead if you have 8 GB RAM.) Then test it:
```bash
ollama run qwen3:8b "Say hello in five words"
```
If it answers, it works. Type `/bye` if it stays open.

### A7. Prepare the project and create your GitHub repo (3 min)
```bash
cp .env.example .env
uv sync
bash scripts/bootstrap_github.sh specproof
```
- 8 GB RAM? Open `.env` (Windows: `notepad .env`, Mac: `open -e .env`), change `qwen3:8b` to `qwen3:4b`, save.
- `uv sync` downloads Python libraries (1–2 min).
- The last command creates a **private** repo on your GitHub and uploads the kit. It ends with `Repo: https://github.com/<you>/specproof (private)`. Open that link to check.

### A8. Keep the laptop awake all night (1 min)
- Plug in the charger. Keep the lid **open**.
- Windows: Settings → System → Power (& battery) → Screen and sleep → set "When plugged in, put my device to sleep after" to **Never**.
- Mac: open a second Terminal window and run `caffeinate -dims`. Leave that window open.
- Make sure the Ollama app is running (its icon is in the taskbar / menu bar).

### A9. Log in to Claude Code and start the overnight build (2 min)
In the project terminal:
```bash
claude --permission-mode auto
```
- First time: it opens a browser to log in. Log in with your **Claude Enterprise** account.
- It asks whether you trust this folder: choose **Yes**.
- If it says auto mode isn't available, exit (`/exit`) and run `claude --permission-mode acceptEdits` instead (it may pause at some commands; see "If it stopped" below).

Then paste the **overnight prompt** (section C) and press Enter. Watch the first few minutes to make sure it starts making commits, then go to sleep.

---

## PART B. Tomorrow morning (about 2.5 hours of your time)

1. **Read the briefing (5 min).** Open `docs/STATUS.md` (or on GitHub). The top section "Morning briefing" lists what works and your to-do list.
2. **Download blocked files (10 min).** Websites sometimes block scripts. For each file listed as FAILED, open its link in your browser, save the PDF into the folder `data/raw/manual/` inside `specproof` with the exact file name shown, then tell Claude Code: "manual files are in". The usual suspects:
   - Eaton Magnum DS page: https://www.eaton.com/ca/en-gb/catalog/low-voltage-power-distribution-controls-systems/front-access-magnum-ds-low-voltage-switchgear.html → browser menu → Print → **Save as PDF** → `EATON-MAGNUM-DS-PRODUCT-PAGE.pdf`
   - Cat C175-16 generator: https://www.cat.com/en_US/products/new/power-systems/electric-power/diesel-generator-sets/1000028916.html → download the spec sheet PDF on the page (or Print → Save as PDF) → `CAT-C175-16-60HZ.pdf`
   - Everything else has its link in `data/sources.yaml`.
3. **Approve the project choices (15 min).** Open `projects/alpha/spec_overrides.yaml`. Each choice says what was picked and why. If they look sensible for a 480 V data center, change `status:` to `approved` and fill `approved_by:` with your name. Tell Claude Code "overrides approved".
4. **Spot-check 15 requirements (15 min).** Claude Code tells you which file. For each item, check the quote really says what the requirement says. Write "ok" or what's wrong.
5. **Optional: check labels on 2 datasheets (30 min)** if the briefing asks.
6. **Record the demo video (60 min).** See part D.
7. **Deck (30 min).** Claude Code writes `docs/pitch/deck.md`. Ask it to export a PDF, or paste the slide text into Google Slides/Canva.
8. **Make the repo public and submit (15 min).** Tell Claude Code "make the repo public", approve when it asks, then submit on Devpost: repo link, video link, deck PDF, Track 03, Students division, all members' names and colleges.

### If it stopped during the night
Open the project terminal, run `claude --permission-mode auto`, and paste:
> Read docs/STATUS.md and continue following docs/AUTOPILOT.md from where you stopped.

If it hit a Claude usage limit, wait until the limit resets, then do the same.

---

## PART C. The overnight prompt (copy everything inside the box)

```text
Read CLAUDE.md, docs/AUTOPILOT.md, docs/STATUS.md and docs/BUILD_PLAN.md.

I'm going to sleep. Follow docs/AUTOPILOT.md and build SpecProof on your own until every step in it is done or blocked.

Rules for tonight:
1. Free only. The AI model is the local Ollama model named in .env (SPECPROOF_LOCAL_MODEL). Never use paid APIs, never add API keys, never sign up for anything, never use Gemini or any hosted model.
2. Don't wait for me. When a step needs a human, do everything around it, add the exact request to "Waiting on human" in docs/STATUS.md, and move on to the next step that doesn't depend on it.
3. I already ran scripts/bootstrap_github.sh: the private GitHub repo exists and main is pushed. Continue M0 from the first task that isn't done.
4. For each milestone, follow .claude/skills/milestone/SKILL.md and finish with .claude/skills/finish-milestone/SKILL.md: branch, tests, one commit and push per task, PR, CI, squash-merge, tag. Don't stop to report between milestones; go straight to the next one.
5. Keep the repo private. Never force-push, delete branches or tags, or change visibility.
6. If something fails 3 times, write it in docs/STATUS.md, push, and continue with the next independent step. If you are about to hit a usage limit, write where you stopped in docs/STATUS.md first and push.
7. When you finish or can't continue, write the "Morning briefing" at the top of docs/STATUS.md as described in docs/AUTOPILOT.md section 5 (written for a beginner), push, and stop.

Start now.
```

---

## PART D. The demo video (you record it; Claude Code prepares everything)
Claude Code can't film your screen or speak for you, so you record it. It prepares the script (`docs/pitch/video_script.md`), a one-command demo (`bash scripts/demo_run.sh`) and the report pages to show.

1. Free recorder: Windows **Clipchamp** (preinstalled on Windows 11) or **Xbox Game Bar** (press Win + Alt + R to start/stop); Mac: press **Cmd + Shift + 5**. Or OBS Studio (https://obsproject.com) on either.
2. Do one practice run reading the script, then record. Up to 5 minutes. Speak simply: problem → live demo → results → how Amber uses it.
3. Upload to YouTube as **Unlisted**, open the link in a private window to check it plays, and paste it into Devpost.

---

## What's free and what's not
Everything here is free: Git, GitHub (free account), GitHub CLI, uv, Python libraries, Ollama and the Qwen3 model, Claude Code through your existing Enterprise plan. Nothing asks for a card. If anything ever asks for payment or an API key, stop and don't enter it.

## What's in the kit (for reference)
- `CLAUDE.md`: rules Claude Code follows. `docs/AUTOPILOT.md`: the overnight plan. `docs/BUILD_PLAN.md`: all milestones and tasks.
- `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/CONTRACTS.md`, `docs/EVALUATION.md`, `docs/DATASET.md`: what the product is and how it's proven.
- `docs/ROADMAP.md`: future ideas. `docs/DEMO_AND_PITCH.md`: video, deck, Devpost text, judge Q&A.
- `docs/STATUS.md`: live progress, written by Claude Code. Check it on GitHub any time.
