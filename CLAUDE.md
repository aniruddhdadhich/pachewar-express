# CLAUDE.md — Hindi Local News Pamphlet Publishing System

Read this at the start of every session. It is the durable contract for this repo.
Source of truth for scope: [docs/PRJOECT_BRIEF.md](docs/PRJOECT_BRIEF.md). This file is the
condensed, operational version — if the two ever disagree, the brief wins and this file gets fixed.

**What we're building:** a WhatsApp voice-note → branded single-image Hindi news pamphlet →
auto-publish (IG + FB) pipeline, for one local reporter in the Malpura–Todaraisingh belt,
Tonk district, Rajasthan. Revenue comes from advertiser slots composed into every pamphlet.

---

## 1. Instruction protocol — ends EVERY message, no exceptions

This is a side project worked on in gaps; context is lost between sessions. After every chunk
of work, close the message with exactly this block:

```
── WHAT I DID ──
<2-4 bullets, files touched>

── WHAT YOU DO NOW ──
<numbered, literal commands to run or clicks to make — no "configure your env", give the exact
 command and the exact expected output>

── HOW TO VERIFY ──
<what he should see if it worked, and the most likely failure + its fix>

── NEXT ──
<the single next step, one line>
```

Rules that go with it:

- **Never assume a manual setup step is done.** API key, account, purchase, dashboard click —
  stop and say so rather than writing code that assumes it exists.
- Anything requiring action outside the terminal (Meta dashboard, buying a SIM, Supabase
  console) gets called out as a **BLOCKER** on its own line.
- **One milestone at a time.** Do not start the next milestone until he says the current one works.

## 2. How to work with him

AI/Backend engineer, ~2.5 yrs — production GenAI, LangGraph multi-agent, GraphRAG, hybrid
retrieval (OpenSearch/Neo4j/Postgres), Temporal. Fluent in Python, FastAPI, async, Docker,
React/TypeScript.

- Be direct. No preamble, no flattery.
- Copy-paste-ready code. Never pseudocode or sketches.
- Small iterations. Don't dump 800 lines and hope.
- **Push back when a decision is wrong** — don't just implement it.
- Don't explain async Python, REST, Docker, or SQL. He knows them.
- Ask all clarifying questions at once, not one at a time.

## 3. Locked decisions — do not relitigate without a real problem

**Input = WhatsApp Cloud API bot, voice-first.** He sends 40 voice notes a day already; that's
zero new skill. Photos → voice note → transcribe → LLM format → rendered pamphlet → ✅ or ✏️
with a spoken correction. Not browser automation. Gboard Hindi typing is the *fallback* for
short corrections only — he cannot type long Hindi paragraphs.

**Render = Jinja2 → Playwright (Chromium) → `element.screenshot()`.** A real browser engine is
mandatory: Devanagari needs proper shaping — matra repositioning, conjuncts (क्ष त्र द्व),
shirorekha joins. Chromium's HarfBuzz gets this right.

> Rejected, do not re-suggest: **Pillow/PIL** (hand-rolled line breaking, mangles conjuncts),
> **Satori / @vercel/og** (weak complex-script shaping, subtly wrong), **resvg / SVG
> rasterizers** (font embedding + shaping pain).

- Output **1080×1920**, `device_scale_factor=2`.
- Font **Noto Sans Devanagari** (400/700/900), **self-hosted** — never a CDN.
- **Unicode end-to-end.** The Chanakya / 4cLipika / converter / email-to-self workflow
  disappears entirely.

**Accounts = new brand assets, not personal profiles.** New Facebook Page under his brand; a new
Instagram professional account linked to it (the IG Graph API only publishes to a Business/
Creator account linked to a Page — personal profiles have no publishing API); a WhatsApp Channel
as the broadcast asset. His personal FB profile and existing WhatsApp groups are the *seeding
mechanism*, not the asset.

**Distribution reality.** WhatsApp Groups: 1024 cap, no legitimate API, manual only. WhatsApp
Channels: no publishing API — he forwards the image, one tap, a gesture he already knows. Design
around this, don't fight it. IG + FB Page: fully automatable. **So: auto-publish IG + FB, hand
him the image for the Channel.**

**Growth loop.** WhatsApp Channel invite link lives in the pamphlet footer. Every forward is a
recruitment ad. Costs nothing.

**Scale.** 5–8 items/day, occasionally 10. Everything fits free tiers. Do not over-engineer.
Postgres-backed simple queue — **no Celery, no Redis** at this volume.

## 4. Client constraints — hard, not preferences

- Not tech savvy. Knows WhatsApp fluently and nothing else.
- **Cannot be asked to install or learn a new app.**
- Moto G Android. Adequate, not powerful.
- All bot copy in **Hindi**. 2–3 buttons per message. No menus, no commands to memorise.
- **He must never touch image editing** — including ad placement. That is the entire point.
- **Name accuracy is make-or-break.** Transcription mangles local proper nouns (Pachewar,
  Malpura, Kanhaiyalal Chaudhary, sarpanch names). Maintain the `glossary` table, inject it into
  the LLM cleanup step, auto-add every name he corrects. A wrong sarpanch name costs him
  reputation — his reputation is the asset.

## 5. Stack

| Layer | Choice |
|---|---|
| API | FastAPI (async) |
| Templates | Jinja2 |
| Render | Playwright + Chromium (~1GB RAM) |
| DB / Storage | Supabase Postgres + Supabase Storage (free tier) |
| STT | Sarvam AI (Saarika) — beats Whisper on Hindi + Rajasthani accent |
| LLM | Gemini 2.x Flash |
| Messaging | WhatsApp Cloud API |
| Social | Meta Graph API (IG + FB Page) |
| Web archive | Next.js on Vercel |
| Queue | Postgres-backed simple queue |
| Hosting | Render or Railway free tier |

Data model starting point (refine as needed): `reporters`, `news_items`, `media`, `advertisers`,
`renders`, `publications`, `glossary` — column lists in §6 of the brief.

## 6. Reference pamphlet — layout spec

Reference image: **[asset/reference/sample.jpeg](asset/reference/sample.jpeg)** — the directory is
`asset/`, singular, everywhere. **Look at the image before touching CSS.**

Top to bottom, as built in the reference:

1. **Red banner strip** — Hindi tagline left; right block: "MALPURA UPDATE" small white above
   "NEWS" large yellow, red circular badge behind the N.
2. **Date line** — dark navy bar, white Devanagari: `11 अगस्त 2026, मंगलवार (मालपुरा)`.
3. **HEADLINES band** — red ground, oversized outlined white wordmark, full bleed.
4. **Photo collage** — 1–4 photos, CSS grid variant chosen by count, `object-fit: cover` +
   `object-position: center`. The reference is the **3-photo variant: two stacked left, one tall
   right**. A yellow location chip (`पचेवर`) overlays the top-right of the tall photo.
5. **Headline** — crimson box, large yellow bold Devanagari, centered.
6. **Body** — white text on dark navy, centered, generous line-height.
7. **Reporter strip** — cut-out reporter photo bottom-left; centered row of circular social icons
   (WhatsApp, Facebook, Telegram, Instagram, YouTube); yellow starburst badge bottom-right;
   centered line `जितेन्द्र सिंह नरुका (चीफ एडिटर) मालपुरा 8949990455`.
8. **Advertiser footer block** — full-width bordered white creative. **Paid inventory.**

Deltas to carry into our build: the reference carries **no WhatsApp Channel invite link** — §4.5
says add one to the footer. The reference file is also ~9:17, slightly narrower than our locked
1080×1920; **1080×1920 stands**, so expect minor vertical re-proportioning.

**Layout fidelity to the reference matters. Get the pamphlet right before wiring the bot.**

### Template system

Categories, each a variant on a shared base layout: `general`, `crime` (darker palette, different
header), `politics`, `shraddhanjali` (condolence — **high revenue**, most-shared format in rural
WhatsApp), `badhai` (**paid**), `mandi_bhav` (auto-generated), `vacancy`.

**Text auto-fit is the part that will actually bite.** A 60-word and a 140-word story cannot
share a font size. Binary-search inside the page: inject text, measure `scrollHeight`, step font
size down until it fits, clamp at a floor. Still overflowing at the floor → send back to the LLM
to tighten the prose. **Never let the layout break.** ~15 lines of JS in the template.

**Ad block is a separate template partial** rendered from an `advertisers` record. Design each
advertiser's block once, store it, compose it into every pamphlet in its date window.

## 7. Build order — one at a time

1. **The loop.** Bot receives photos + voice note → transcribe → LLM cleanup → render ONE
   template → send image back. Nothing else. Ship it, watch him use it for ten days.
2. **Templates + glossary.** All category variants, collage variants, auto-fit, name correction.
3. **Auto-publish.** IG + FB Page via Graph API, publication tracking, retries.
4. **Ad system.** Advertiser CRUD, slot scheduling, footer composition, printable rate card.
5. **Web archive.** Next.js, SEO, sitemap, Hindi text indexed.
6. **Reels.** ffmpeg, Ken Burns pan, Hindi TTS, IG Reels + YouTube Shorts.
7. **Zero-effort recurring content.** Daily mandi bhav, vacancy/exam alerts.

All of it gets built. The sequence exists because the input step can invalidate everything
downstream, so it is validated first.

### Current status — 2026-08-11

**Milestone 1, render half: done.** Repo scaffolded; the pamphlet renders end-to-end from a
`Pamphlet` model with zero external calls or credentials.

Verified working:
- Output is 2160×3840 (1080×1920 @ `device_scale_factor=2`).
- **Devanagari shaping confirmed** against the probe — `द्वि` (i-matra spanning a conjunct),
  `र्क` (repha above), `कर्त्ता`, `राष्ट्र` (ष्ट्र) all shape correctly, shirorekha continuous.
  Pitfall #1 is closed; the Chromium decision is empirically justified.
- All four collage variants; 3-photo matches the reference (two stacked left, one tall right).
- Auto-fit: 180-word body drops to 34.2px, everything shorter sits at the 51.5px ceiling,
  nothing overflows at the floor. `RenderResult.needs_tightening` is the LLM-retry signal.
- Advertiser footer composes from an `Advertiser` record; optional.
- Channel invite line added to the footer — the growth loop, absent from the reference sample.

Decisions taken this session:
- Approval is **WhatsApp-only**; no web admin until Milestone 4 needs one for ads.
- Brand values in `samples.py` are **placeholders**, not his live identity. Real values get
  seeded from the DB once the brand is decided.
- Second SIM is **procured**. Meta accounts and all API keys are still outstanding.

**Milestone 1, bot loop: built and runnable, unproven against live services.**
`scripts/run_pipeline.py` replays photos → voice → transcribe → cleanup → render → ✏️ correction
→ ✅ approve with zero credentials. Real adapters for WhatsApp Cloud API, Sarvam and Gemini are
written; blank keys engage fakes.

Verified: state machine transitions, 4-photo cap, voice-before-photo guard, typed-text fallback,
approve/cancel, webhook parsing for all message types, HMAC signature rejection, EXIF rotation
baked in and stripped on ingest, and the overflow → `tighten()` → re-render retry.

**Not verified, and cannot be until keys exist:** every real HTTP path — Cloud API send/upload/
download, Sarvam transcription, Gemini structured output. The correction step's *wiring* is
tested, but `FakeCleaner` ignores its input, so a correction currently produces a byte-identical
render. Its real effect is unproven. Do not report the correction feature as working.

Known gaps:
- `reporter.jpg` is a rectangular crop, not a cut-out; needs a transparent PNG.
- Only `general.html` exists. The other six categories are Milestone 2.
- Sessions are in-memory: a restart loses in-flight drafts. Acceptable at 5-8/day.
- No idempotency on `message_id` — Meta retries would re-process a voice note.
- The pamphlet is a structural clone of the reference, not a designed artefact. **He has said
  design is deferred, not accepted** — revisit before he shows it to advertisers.

**Next:** either (a) real credentials, then swap fakes off one service at a time and verify each
HTTP path, or (b) Milestone 2 template variants, which need no credentials.

**Keep this section current at the end of every milestone.**

## 8. Known pitfalls

1. **Devanagari shaping** — verify conjuncts in the very first screenshot test, using
   `क्ष त्र ज्ञ द्व श्री हिं`.
2. **Playwright cold starts** on free tier — keep the browser warm, reuse contexts.
3. **Text overflow** — test with 40-word and 180-word bodies.
4. **Photo EXIF rotation** — phone photos arrive rotated. Normalise on ingest.
5. **WhatsApp 24-hour window** — fine for the he-initiates loop; scheduled sends need approved
   templates.
6. **Meta app review** — IG publishing permissions need review, and it takes time. Start early.
7. **Legal exposure** — he owns defamation risk as publisher. Soft confirm in the bot
   (`क्या यह पुष्ट है?`) before publishing anything naming an individual in a crime story.

## 9. Open blockers and questions — raise, don't code around

**BLOCKERs (his action, outside the terminal):**
- **Second phone number for the bot** — must be separate from his personal WhatsApp. Cheap second
  SIM. Procurement, not code. Raise on day one.
- New Facebook Page + linked Instagram professional account.
- Meta app review for IG publishing.

**Non-code risks to surface in conversation, not in a commit:**
- **Employer conflict** — he still writes for the Hindi daily. Publishing the same reporting on
  his own channel may breach exclusivity norms. Can kill the project.
- **Functionary ad packages** are where editorial credibility gets sold off, and his reputation
  *is* the asset.

**Open questions awaiting his answer:**
- Multiple reporters eventually (franchise to other towns)?
- Approval on WhatsApp only, or is a minimal web admin worth it?
- Watermark photos sent in by the public?
- Retention policy for source photos?

## 10. Repo facts

```
app/
  config.py        settings; every credential has a fake, auto-engaged when blank
  main.py          FastAPI app, warms the browser at startup, /health
  render/
    models.py      Pamphlet / Reporter / NewsItem / Photo / Advertiser + Hindi date line
    browser.py     BrowserPool — one warm Chromium, reused context
    pamphlet.py    render_pamphlet() -> RenderResult (png + per-region fit status)
    samples.py     placeholder fixtures + CONJUNCT_PROBE
  pipeline/
    orchestrator.py  Bot — the whole loop; all Hindi copy lives here
    session.py     Draft + DraftState machine, in-memory store
    stt.py         Sarvam Saarika | FakeTranscriber (messy speech, mangled name)
    llm.py         Gemini structured output | FakeCleaner; .tighten() for overflow
    glossary.py    local proper nouns, injected into the cleanup prompt
  whatsapp/
    client.py      Cloud API (upload->send for images) | FakeWhatsAppClient; HMAC verify
    types.py       parse_webhook() flattens Meta's envelope
    webhook.py     GET verify + POST receive, backgrounded so Meta isn't kept waiting
  store/media.py   ingest: EXIF baked in, metadata stripped, downscaled
  templates/
    base.html      full layout + the auto-fit script (window.__fit)
    pamphlet/      one file per category; general.html extends base
    partials/      _collage, _socials, _ad_footer
    static/css/pamphlet.css   rendered through Jinja so {{ static }} resolves
    static/fonts/  Noto Sans Devanagari 400/700/900 + Anton — self-hosted, committed
scripts/render_sample.py     --all renders every layout variant to out/
scripts/run_pipeline.py      replays a full bot conversation, no credentials needed
tests/                       24 tests, ~27s
asset/reference/             sample.jpeg + photos/ cropped from it as fixtures
out/                         renders, ingested media, gitignored
```

- Pipeline demo: `.venv/bin/python scripts/run_pipeline.py`
- Layout variants: `.venv/bin/python scripts/render_sample.py --all`
- Serve: `.venv/bin/uvicorn app.main:app --reload`, then `curl localhost:8000/health`
- Tests: `.venv/bin/python -m pytest -q`
- Credentials: copy `.env.example` to `.env`. **A blank key silently engages a fake** —
  `/health` reports exactly which services are live vs faked. Check it before believing a demo.
- `pyproject.toml` drives a uv venv at `.venv/`. Chromium via `playwright install chromium`.
- Photos and fonts are passed to Chromium as absolute `file://` URLs, and the page is served
  from a real temp file rather than `set_content`, so subresources resolve under one scheme.
- **The Playwright browser belongs to the event loop that created it.** The test fixture is
  function-scoped for that reason; a module-scoped one deadlocks. In production the pool starts
  once at app startup and stays warm.
