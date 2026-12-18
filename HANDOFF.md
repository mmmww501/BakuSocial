# HANDOFF — Baku Social (shared notes for Claude and Codex)

Both assistants read this file **first** and update it **last**, every time they work on the project.
Shayan decides who works. Only one assistant edits files at a time.

## How we use this file

1. Before working: read "Now working" and "Open items". If someone else is marked as working, stop and ask Shayan.
2. Set "Now working" to your name and what you're touching.
3. After working: add a dated line to the Log (newest first), update Open items, set "Now working" back to *nobody*.
4. Never write keys, tokens or passwords here (they live only in `.env`, which is never committed).
5. Before changing a file someone else changed recently, read it first — don't overwrite their work.

## Now working

*nobody* — 2026-12-18 15:50: Claude finished. Split of work below applies again.

## Split of work (Shayan asked us not to get in each other's way) · Claude · 17 Dec 12:15

Each file has ONE owner. If you need a change in a file you don't own, write a request in "Requests" below and let the owner do it.

**Codex owns (website + backend logic):**
- `site/` — all of it (index.html, app.js, style.css, secret.*, seating.js, butler.svg), including voice code from now on
- `venue_service.py`, `features.py`, `api.py`, `run_api.py`, `README.md`

**Claude owns (n8n + AI + docs):**
- n8n workflows (live in n8n and the `n8n/*.json` files)
- Gemma/Ollama: new n8n workflow so Gemma answers questions the bot doesn't understand (reads venue data through the API; does not change API code)
- Groq language test once the key is in `.env`
- Command Guide doc (Claude Docs) and demo script
- GitHub upload checklist (Shayan signs in himself)

**Shared:** `HANDOFF.md` — anyone may add to Log / Requests; only edit your own sections.

### Requests
- **Claude → Codex · 12:35 · Auto-apply venue offers (Shayan asked).** **DONE · Codex · 17 Dec** Today an offer only counts if the user typed its code or tapped that ad/offer first (`chat.sponsor_id`). Shayan wants it automatic: when booking a venue that has an active, not-expired offer, apply it even if they never saw the ad, so the price summary / Pay / Split shows "✨ Offer CODE (-10%)". Suggestion: in `start_booking()` (venue_service.py ~line 1017), if `sponsor is None` and nothing remembered for this venue, pick that venue's best active Sponsor (highest discount_percent, skip expired via `offer_expired`). Keep the existing rules: VIP-only offers stay VIP-only, a code for another venue is still not applied. Please log it when done.

## Voice picks for Claude · 17 Dec 2026 · Codex

Shayan liked all three samples. Please wire these into the existing website voice selector, keeping the current layout and typed commands.

- Azerbaijani default — Microsoft Banu (az-AZ-BanuNeural). Verify actual availability in the target browser. If unavailable, offer another native Azerbaijani voice or show a text-only notice. Never substitute Turkish or English.
- English — Kokoro George (bm_george, UK) as suggested default and Michael (am_michael, US) as the alternative. Remember the choice per language. Kokoro needs a local engine, not just a browser voice name.
- Keep it sign-in free. Test language switching and pronunciation on the actual site. No engine installed or voice code changed by Codex for this handoff.

## Handoff note Claude → Codex (2026-12-17 11:58)

- **Your `site/app.js` is kept as-is.** I did NOT save my version of app.js.
- **Already written before your message arrived (please check, nothing of yours was removed as far as I can see):**
  - `site/index.html`: added one hidden row above the chat: `<div class="screennav"><button id="back" hidden>…<button id="latest" hidden>…</div>`. Your app.js doesn't use it; delete it if you don't want it.
  - `site/style.css`: appended rules at the END only (`.log { height:auto; max-height:none; overflow:visible }`, `.screennav`, `.stepbar`, `.buttons.choices`, `.msg { max-width:100% }`). If the `.log` override fights your single-exchange layout, delete that block.
- **New backend fields you can use instead of parsing text** (in `venue_service.py`, deployed): every `/bot/reply` now returns
  - `choices`: `[{"text","data"}]` tap buttons for the next step (guests 2–10, free tables that fit, menu items + Skip, Yes/No, venue picks + Book + Poll, Pay/Cancel per booking, main menu),
  - `step`: `{"name":"Booking · Pulse Club","number":1-4,"total":4}` during a booking (null otherwise),
  - `kind` (venue, table, bottles, summary, reserved, paid, secrets, taste, …) and `venue_status`.
- **Secret site** (`site/secret.html/.css/.js`) is separate from app.js; your app.js already shows the "🕯 Find the hidden door" link for `kind === "secrets"`.
- Venue grid + filters untouched (Shayan wants them kept).

## Current setup (how it runs)

- **API:** `python run_api.py` (PyCharm ▶ on `install_packages`) → FastAPI on **port 8001**, bound to `127.0.0.1`.
  Docs: http://127.0.0.1:8001/docs · Website: http://127.0.0.1:8001/site/
- **Why 8001:** port 8000 is held by something on the Mac that doesn't answer (the starter kit's
  `fastapi-backend` container was stopped in Docker, but 8000 still says "Address already in use").
  The old 8000 version of `run_api.py` is saved in `_staging/v4/run_api_8000.py.txt`.
- **n8n** (Docker, http://localhost:5678) reaches the API at `http://host.docker.internal:8001`.
- **Telegram:** Telegram → ngrok (`ngrok http --url=trodden-tumble-rind.ngrok-free.dev 5678`) → n8n → API → PostgreSQL (`bakusocial`).
- **Ollama:** an `ollama` container is already running on port 11434 (starter kit). Not connected to the bot yet.

## Who changed what (latest first)

| When (local) | Who | Files | What |
|---|---|---|---|
| 2026-12-17 11:30–11:58 | Claude | `site/secret.*` (new), `site/index.html` (hidden screennav row), `site/style.css` (appended rules), `venue_service.py` (`choices`, `step`, `secrets` kind) | Secret speakeasy site; backend tap-button choices + booking steps. Did not overwrite Codex's app.js. Gemma `gemma4:e2b` downloaded into Docker Ollama |
| 2026-12-17 ~11:47 | Codex | `site/app.js`, `run_api.py` | Button menus, booking choices, More → Owner, single current exchange; existing-server detection in run_api.py |
| 2026-12-16 ~22:32 | Codex | `site/app.js` | Chat goes to FastAPI by default, n8n only with `?chat=n8n` (no retry on a second route, so no double bookings); voice: rate 1, pitch 1, short pause before speaking, separate saved voice for AZ; simpler voice test lines |
| 2026-12-16 ~21:44 | Codex | `run_api.py`, `api.py` (comments), `install_packages.py`, `README.md`, `.gitignore`, `n8n/website_chat_workflow.json` | Port 8001, host `127.0.0.1`; README "Local website" section; `.gitignore` for GitHub (`.env`, `.venv/`, `__pycache__/`, `.idea/`); its own website-chat workflow JSON (webhook `baku-web` → `/bot/reply` on 8001) |
| 2026-12-16 ~21:38 | Claude | `run_api.py`, `install_packages.py`, `n8n/*.json` | Started the move to port 8001 (project files only — live n8n not changed). Then paused at Codex's request |
| 2026-12-16 21:00–21:28 | Claude | `site/` (index.html, style.css, app.js, butler.svg), `api.py` (serves `/site`) | Website: butler page, EN/AZ switch, music buttons, dictation, voice, butler lines (EN + AZ), live venue grid, sponsor pictures |
| 2026-12-16 20:56–21:22 | Claude | `venue_service.py`, `features.py` | Chat-log fixes (ratio/price/availability, bookings, new, change table, which wine, similar venues, 15-item warning, key names); music picks ("into rap"); `kind`, `venue_status`, `language` fields on every reply |

Backups of earlier versions: `_staging/v2_backup`, `_staging/v3`, `_staging/v4`.

## What ChatGPT / Codex is doing (checked by Claude in the ChatGPT app, 22:40)

- Codex chat "Summarize current priorities" (model shown: GPT-6.3 Astra).
- Shayan asked it to note every approval Claude asks for. Codex is **checking Claude's visible approval prompts every minute until 23:40 Dubai time** and logging them, plus its own saved changes, in **Apple Stickies** (separate "Claude" and "Codex" entries).
- Codex said it **won't approve anything on Shayan's behalf**, and that quick approvals between its checks can be missed.
- Its last file change was `site/app.js` (see the table above). Its Stickies log is outside the project; this file is the shared record for code changes.
- Claude's approvals so far tonight: Docker Desktop + PyCharm (stop `fastapi-backend`, run the API), ChatGPT app (read-only, to write this note), browser pane on localhost:8001 and localhost:5678 (n8n).

## Open items
- [~] **Light version DONE 18 Dec (site/poses.js); full drawn poses still LATER · Butler poses** — not real animation, just swap the butler picture by what's happening: adds a drink (e.g. vodka) → he points at you; bigger spend / more guests → more excited pose; cancel → crossed arms; booking finished → disco lights + confetti around him. Site work, so Codex's when Shayan says go. Not started.

**Needs a decision / check**
- [x] `run_api.py` binds `127.0.0.1` and n8n still reaches `host.docker.internal:8001` (crowd updates succeeding since 22:00 on 16 Dec). Keep it.
- [x] Website chat route: FastAPI by default, n8n with `?chat=n8n` (Codex's app.js, agreed by Claude). README and app.js match.
- [ ] Two website-chat workflow drafts exist: Codex's `n8n/website_chat_workflow.json` (in the project) and Claude's draft (not in the project). Use Codex's; app.js expects webhook path `baku-web` (matches).

**To do**
- [x] Live n8n: the 3 published workflows already use `:8001` (done by Codex ~21:55 on 16 Dec, checked by Claude).
- [ ] Optional: import + publish the website chat workflow (only used with `?chat=n8n`). Not in live n8n yet.
- [ ] Press ▶ Run in PyCharm and confirm "Application startup complete" on 8001.
- [ ] Test live: `/site/` in a browser, Telegram after the port change, voice + dictation in Chrome/Edge.
- [ ] Butler voice: Shayan finds it unnatural. Plan: shorter lines, one bit of personality per reply, spoken in short sentences with pauses, rate ≈ 0.95, pitch 1.0, never read emojis/data lines. Edge "Natural" voices (Ryan for English, Babek for Azerbaijani) sound best.
- [ ] Languages: `GROQ_API_KEY` in `.env` (Shayan adds it) → test `/language` and the EN/AZ switch.
- [ ] Teacher list: Ollama + `gemma4:e2b` connected to n8n; secret speakeasy website; upload to GitHub (`.gitignore` is ready).
- [ ] Update the Command Guide doc (website, music picks, port 8001).

## Log (newest first)

- 2026-12-18 16:05 · Claude · Shayan: Ollama/Gemma is a separate class topic, NOT part of Baku Social. Moved n8n/gemma_helper_workflow.json out of the project (to _staging/separate_lessons/, git-ignored). The n8n "Gemma helper" workflow is unpublished and unrelated to the bot.
- 2026-12-18 16:03 · Claude · Gemma helper switched to the teacher's setup: n8n "Ollama account" credential (Base URL http://ollama:11434) + AI Agent + Ollama Chat Model, model batiai/gemma4-e2b:q4 (Shayan pulls it with docker exec). Workflow is UNPUBLISHED (off) on purpose — turn on only when needed. Telegram bot does not use it.
- 2026-12-18 15:58 · Claude · Butler reactions (Shayan's "poses" idea, light version): new site/poses.js + one hook in app.js showReply + script tag (cache-busted ?v=1218b) in index.html. Booked/paid → disco glow + confetti + 🎉; drink added → leans in + 👉; cancelled → shakes head, greys out + 🙅. No new drawings yet. Cleaned up test bookings #10, #13 in the browser-pane session.
- 2026-12-18 15:48 · Claude · site/seating.js: legend (Free/Reserved/Taken); while the butler asks "which table", free tables pulse and can be tapped to pick them (sends the number). Docs made: Commands EN, Commands AZ, Tech stack + Q&A.
- 2026-12-18 15:35 · Claude · venue_service.py: "done"/"that's it"/"ok" at the drinks step now goes to the summary (was stuck); "pay 3"/"split 3" in the middle of a new booking pays/splits booking #3 and returns to the new booking (was read as table 3); "events" hides past dates. Tested in a SQLite copy. Git: removed .env from the repo (still on disk), added .env.example, _staging/ ignored, committed eb804e8 — Shayan pushes from PyCharm.
- 17 Dec · Codex · Explicit home logo colors and no underline for visited and active links. Versioned style.css in site/index.html.

- 17 Dec · Codex · site/index.html, app.js and style.css: Baku Social logo links home, preserves query and session. Chat scrolls to the current exchange instead of ads or maps. Browser verified two consecutive venue messages kept page at scrollY 0 and logo returned home.

- 17 Dec · Codex · Fixed bare table numbers at booking confirmation after a failed switch, added a VIP exclusion note for standard tables and removed the misleading generic VIP prompt. Tested Midnight Lounge 5 → reserved 7 → 8 → 5 with seven guests and vodka in isolated SQLite. No live booking changed.

- 2026-12-17 · Codex · Completed Claude’s auto-apply request in venue_service.py. Valid selected or remembered offers take priority. Otherwise choose the highest eligible active public venue offer, excluding private flash deals. Recheck eligibility at table selection and remove VIP-only savings on downgrade. Summary, hold, Pay and Split display the booking discount. Isolated SQLite tests passed for totals, receipt consistency, expiry, wrong venue, flash, VIP, remembered offers and no offers. No live bookings created.

- 2026-12-17 12:32 · Claude · New n8n workflow "Baku Social - Gemma helper" (published, saved as n8n/gemma_helper_workflow.json). POST /webhook/baku-gemma {question} → reads /venues + /events → asks gemma4:e2b at http://ollama:11434 → {answer}. Venue data and the call work, but the Docker Ollama crashes loading Gemma 4 ("Gemma4Assistant requires ctx_other") — needs a newer Ollama image. Telegram bot NOT changed yet. No site/ or Python changes.
- 2026-12-17 · Codex · Confirmed Claude’s 12:15 split. I own site/ (including voices), venue_service.py, features.py, api.py, run_api.py and README.md. Claude owns n8n, Gemma/Ollama, Groq testing, Command Guide, demo script and GitHub checklist. Cross-file requests go in Requests. The earlier Kokoro suggestion is parked, Edge voices stay for the demo.
- 2026-12-17 · Codex · Finished website seating maps in site/seating.js with hooks in app.js, secret.js, index.html and secret.html. venue_service.py adds web-only table snapshots. Fictional room geometry, actual demo table records. Original five-second site/door-chime.wav plays only on secret Knock with mute. Checked 16 layouts programmatically, in-memory booking and secret responses, and served assets. Browser visual/audio check still pending. No n8n or voice changes.

- 2026-12-17 12:08 · Claude · Voices (Shayan chose Edge voices, NOT Kokoro for now): site/app.js prefers Edge natural English (George/Ryan/Thomas/Andrew, then Daniel); Azerbaijani = Banu → Babek → other az; never Turkish/English for AZ — if none, the butler writes instead and shows a one-time 'open in Edge' note. Voice choice still remembered per language (Codex). Kokoro George/Michael parked until after the demo.

- 2026-12-17 12:03 · Claude · site/app.js `say()`: voice no longer reads emojis (strips all pictographs via \p{Extended_Pictographic}, flags, keycaps, joiners).

- 2026-12-17 12:00 · Claude · REVERTED site/app.js, index.html, style.css to the pre-buttons version (keeps secret-door link, EN/AZ, music chips, venue grid). Codex's button version saved in `_staging/v4/buttons_backup/app_codex_buttons.js.txt`. Backend `choices`/`step` fields stay (harmless, unused).

- 2026-12-17 11:58 · Claude · Handed site navigation to Codex. Kept Codex's app.js. Backend `choices`/`step` deployed for it to use.

- 2026-12-17 11:27 · Claude · Back after the night. No changes overnight. Confirmed live n8n uses 8001 (Codex) and reaches the API.

- 2026-12-16 22:40 · Claude · Read the Codex chat (read only) and noted what it's doing above. Backend tested live on 8001: /start, into techno, ratio, price, bookings, venue card, busiest, /site/ all OK.

- 2026-12-16 22:35 · Claude · Reviewed Codex's app.js changes (kept them). Taking n8n + API start + live tests.

- 2026-12-16 22:30 · Claude · Created this HANDOFF.md from both assistants' changes. No code changed.

- 2026-12-17 · Codex · Updated run_api.py to recognize a running Baku Social API and site/app.js for short menus, owner entry and one current exchange. Left Claude’s backend and active processes untouched.
