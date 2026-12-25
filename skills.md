# NavUtkarsh x Leo Hackathon — Safe Push & Leaderboard Maximization Guide

This guide documents all automated rules, anti-plagiarism checks, warning triggers, and scoring criteria enforced every **5 minutes** by the NavUtkarsh Repo Monitor, so every team member can push safely with **0 flags, 0 warnings, and maximum leaderboard scores (95–100/100)**.

---

## 1. Authorized Collaborators & Git Author Rules

- **Max collaborators:** `6` total (`4` team members + `2` organizers: `omspradippatil`, `nav-utkarsh`).
- **Authorized team members for `Dhruveshbhamare11/DJDA-Navutkarsh`:**
  - `Dhruveshbhamare11`
  - `Dipakshah13`
  - `jayshinde0567-jpg`
  - `adityakonda31`
- **CRITICAL (`UNAUTHORIZED_PUSHER`):** Every commit's Git author/email must belong to one of the authorized GitHub accounts above. Before committing, verify your local git config:
  - Check: `git config user.name` and `git config user.email`
  - Ensure your commit email matches a verified email on your authorized GitHub account.

---

## 2. Hard Plagiarism Rules (What Marks a Repo `FLAGGED`)

Only **3 rules** mark a repository as **`FLAGGED`**:

1. **`CODE_MATCH_ONLINE` (CRITICAL):**
   - Live GitHub Code Search checks distinctive non-boilerplate source lines against public GitHub repositories.
   - Even common generic lines (e.g., generic state hook names or copied tutorial snippets) can trigger a match.
   - **Rule:** Write 100% original code with domain-specific component, variable, hook, and function names. Never copy-paste snippets from tutorials, templates, or existing repositories.
2. **`TEAM_TO_TEAM_COPY` (CRITICAL):**
   - Normalized SHA-256 hash scan detects identical non-trivial source files shared between two hackathon teams.
   - **Rule:** Never share or reuse source files from other teams.
3. **`THIRD_PARTY_COPYRIGHT` (HIGH):**
   - Detects foreign `Copyright (c)` headers attributing code to external authors or organizations.
   - **Rule:** Only include your own team's `LICENSE` file; never paste third-party license headers into source files.

---

## 3. Advisory Warning Rules (Avoid All `WARNING` Notices)

1. **`BULK_CODE_DUMP`:**
   - Triggered if a **single commit** adds `>= 5,000` code lines OR `>= 80` code files (excluding lockfiles, snapshots, generated files, and merge commits).
   - **Safe limit:** Keep every commit well under `3,500` LOC and `< 60` code files. Split large features into multiple logical commits.
2. **`FOREIGN_REPO_REF`:**
   - Triggered if any file (including `README.md`) contains links to external GitHub repositories.
   - **Rule:** Never put external `github.com/` URLs in `README.md`, comments, or source files.
3. **`VENDORED_MINIFIED_CODE`:**
   - Triggered by committed `.min.js` or `.min.css` vendor bundles.
   - **Rule:** Install libraries via `npm` (frameworks like React, Next.js, Tailwind CSS, Vite, Express, etc. are fully allowed) and let your bundler build them—never commit minified vendor files.
4. **`HARDCODED_SECRET` / `.env` Committed (CRITICAL Warning):**
   - Never commit `.env` files, API keys, tokens, or private keys.
   - Always include `.gitignore` (ignoring `.env`, `.env.*`, `node_modules/`, `dist/`, `build/`) and provide `.env.example` with placeholder values only.

---

## 4. How to Score 95–100/100 on Every Metric

### A. Code Quality Score (100 Points Total = 5 × 20 pts)
1. **Docs (20 pts):** Include a clear `README.md` (`>= 200` characters) explaining the project, architecture, setup, and usage (without external GitHub links).
2. **Modularity (20 pts):** Organize code into clean directories (`src/components`, `src/hooks`, `src/utils`, `src/services`, etc.), keep every source file **`<= 400` lines**, and break logic into small, single-purpose functions.
3. **Maintainability (20 pts):**
   - Maintain **~9–15% comment density** (concise docstrings and "why" comments; repos under ~2% lose more than half these points).
   - Keep `TODO` / `FIXME` comments to a minimum.
4. **Reliability (20 pts):**
   - Include explicit error handling (`try/catch`, `try/except`, error boundaries, null/response checks) in **`>= 40%` of code files** (below 40% caps this category at 16/20).
   - Zero hardcoded secrets.
5. **Hygiene (20 pts):** No `node_modules/`, `dist/`, `build/`, binary leftovers, or empty placeholder files.

### B. 12-Point SEO Audit (100 Points Total for Web Apps)
Ensure your HTML entry point (or Next.js App Router `metadata`) and `public/` folder include **all 12 items**:
- `<title>` tag present (**15 pts**)
- `<title>` length between **15 and 70 characters** (**5 pts**)
- `<meta name="description" content="...">` (**15 pts**)
- `<meta name="viewport" content="width=device-width, initial-scale=1.0">` (**10 pts**)
- `<html lang="en">` attribute (**5 pts**)
- **Exactly one `<h1>`** per page — not `0` and not `2+` (**10 pts**)
- Non-empty `alt` attribute on every `<img>` (**10 pts**)
- Open Graph meta tags: `og:title`, `og:description`, `og:type` (**10 pts**)
- `<link rel="canonical" href="...">` (**5 pts**)
- JSON-LD structured data `<script type="application/ld+json">` (**5 pts**)
- `public/robots.txt` (or `robots.txt` at web root) (**5 pts**)
- `public/sitemap.xml` (or `sitemap.xml` at web root) (**5 pts**)

### C. Best Practices & Team Evaluation (100 Points Total)
- `README.md` (`>= 200` chars): **15 pts**
- `.gitignore` present: **10 pts**
- No `.env` committed: **15 pts**
- No hardcoded secrets: **15 pts**
- Linter / formatter config (e.g., `eslint.config.js` / `.prettierrc`): **10 pts**
- Automated tests present (e.g., Vitest / Jest / Playwright test files): **10 pts**
- Good commit messages (`>= 70%` descriptive, e.g., `feat: add ...`, `fix: ...`, `test: ...`): **10 pts**
- Error handling in `>= 40%` of code files: **5 pts**
- Deployment / CI readiness (e.g., `.github/workflows/ci.yml`, `vercel.json`, or `Dockerfile`): **5 pts**
- `LICENSE` file present (team's own copyright): **5 pts**

---

## 5. Safe Pre-Push Checklist (Run Before Every `git push`)

1. **Verify Git Author:** Confirm `git config user.name` and `git config user.email` belong to an authorized team member.
2. **Check Staged Files:** Run `git status` and ensure no `.env`, `node_modules/`, `dist/`, `build/`, or `.min.js`/`.min.css` files are staged.
3. **Scan for Secrets & External GitHub Links:** Ensure no API keys, tokens, or external `github.com/` URLs exist in staged files or `README.md`.
4. **Check Commit Size:** Run `git diff --cached --stat` and confirm the commit adds **`< 5,000` lines** and **`< 80` code files**. Split into multiple commits if larger.
5. **Verify File Sizes & Quality:** Ensure no source file exceeds `400` lines, comments are present (~9–15%), and `>= 40%` of code files handle errors explicitly.
6. **Run Lint & Tests Locally:** Ensure linter and automated tests pass before pushing.
7. **Use Clear Commit Messages:** Follow Conventional Commits (e.g., `feat: implement dashboard layout and filters`, `test: add unit tests for scoring utils`).
8. **Encourage Balanced Team Commits:** Have all active teammates push their own original commits from their own authorized GitHub accounts for healthy team balance.
