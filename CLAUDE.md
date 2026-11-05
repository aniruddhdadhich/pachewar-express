# CLAUDE.md — Hindi Local News Pamphlet Publishing System

Read this at the start of every session. It is the durable contract for this repo.
Source of truth for scope: [docs/PROJECT_BRIEF.md](docs/PROJECT_BRIEF.md). This file is the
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
- Type system, **all self-hosted** — never a CDN (redesign 2026-10-29):
  **Rozha One** masthead wordmark · **Anek Devanagari** (variable, wght 100-800,
  wdth 75-125) headlines and UI · **Mukta** body copy · **Noto Sans Devanagari**
  fallback only. **Anton is deleted** — Latin-only, and the brand is Devanagari.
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
| Render | Playwright + Chromium (~200MB, measured — not the ~1GB assumed) |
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

## 6. Pamphlet — layout spec

**Default theme: `akhbaar_leheriya` — chosen by him, 2026-10-29.** News stories (general /
crime / politics) render through a *theme* in `app/templates/themes/`, picked by
`settings.pamphlet_theme`. Cards and tables (shraddhanjali, badhai, mandi_bhav, vacancy) keep
their own templates in `pamphlet/`. Four themes exist and **all are kept** — he wants to expand
designs and themes later: `akhbaar_leheriya` (default), `akhbaar`, `cinematic`, `leheriya`.
Compare them all on one story with `scripts/themes.py`.

There is no reference image. `asset/reference/` was deleted on 2026-10-29 at his instruction.
References that shaped the themes: Al Jazeera story cards (two-tone headline bars → `cinematic`),
Kurdistan24's social package (light ground, one brand bar → `akhbaar`), and the Hindi broadsheet.

**`akhbaar_leheriya`, top to bottom** — print credibility (his reputation was built at a daily)
plus exactly one signature element that is unmistakably local:

1. **Nameplate** on newsprint (`#f5f0e5` + faint fractal-noise grain): tagline
   `पचेवर क्षेत्र की हर खबर, सबसे पहले`, brand in **Noto Serif Devanagari 900 at width 78**.
2. **Leheriya ribbon** — Rajasthan's wave-dyed safa pattern, inline SVG — in place of the
   broadsheet's thick rule. Then the dateline row: date left, category in red right.
3. **Headline**, centred: condensed black serif (wdth 70); the clause after the first comma in
   red (`Pamphlet.headline_parts`).
4. **Photos** — justified layout, see below. Credit `फोटो: <reporter>` beneath, right-aligned.
   The place name is NOT repeated under the photos (his call: redundant there).
5. **Story**, centred, serif, opening with the place in red bold — `बनारस।` — the Hindi
   newspaper dateline convention.
6. **Leheriya ribbon**, then the **red byline bar**: cut-out, name, `पत्रकार, <brand>`, and the
   phone in a white pill as one unbroken run of digits (`9982111841` — his call, not 5+5).
7. Advertiser footer only when a day is sold. No strip below the red bar: the client uses a
   WhatsApp **group** now, not a Channel; its link goes in the message caption
   (`Pamphlet.whatsapp_caption`, `group_link` in `app/reporters.py`).

**Text is centred** in this theme (his call). Body auto-fit runs 26–56px: a short story grows to
fill the height the photos don't need instead of floating.

**Photo layout — `__layout` in `themes/_shared.html` — his rules, 2026-10-29.** Area A (between
headline and story) is DIVIDED into one frame per photo, frames spanning A's full width. Frame
proportions come from the photos' shapes so each photo fills its frame. **Never clip** (contain).
- **1** — all of A.
- **2** — side by side; width shared in proportion to shape, held to 30–70%. Similar shapes ≈ 50/50,
  landscape beside portrait ≈ 70/30.
- **3** — one photo in a 50–60% column, the other two stacked in the rest. Whichever photo fills
  the big column best goes there (usually the most portrait-shaped); photo 1 wins a close call.
- **4** — 2×2. Two landscapes + two portraits = checkerboard (row 1: L, P; row 2: P, L).
  Otherwise the pairing that fills best, his order winning a close call.

A is only as tall as its frames need, up to the template's budget; the rest goes to the story
(`data-photo-zone`). **Encode his rules, don't search:** two earlier engines optimised a score
(total area; then √area) and both produced layouts he rejected — the lead shrunk to a thumbnail,
then a portrait given the wide frame because its area grows quadratically with height.

**Delivery is JPEG.** WhatsApp Cloud API rejects images over 5MB; the 2160×3840 PNG with paper
grain is ~5.8MB. `whatsapp/client.py:as_jpeg` re-encodes at q92 with 4:4:4 chroma (keeps the red
and the leheriya crisp) → ~1.7MB. WhatsApp re-encodes to JPEG anyway, so the reader loses nothing.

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

**MILESTONE 1 IS PROVEN — 2026-08-12.** He sent a real photo and a real voice note from his
phone through the live WhatsApp Cloud API, and got a correct pamphlet back. Transcription,
cleanup, render and delivery all worked end to end against live services. The loop is real.

Fixed on the back of first real use: a photo arriving while a pamphlet awaited approval was
appended to the *old* draft. At 5-10 items/day that is a daily annoyance, so new photos now
start a fresh story (`🆕 नई खबर शुरू की।`).

**Measured, not assumed:** warm Chromium is ~172MB, ~198MB after five renders; with Python the
whole thing is ~250MB. A 512MB free tier is viable — the brief's ~1GB figure was wrong.

**Milestone 1, bot loop: built and runnable, unproven against live services.**
`scripts/run_pipeline.py` replays photos → voice → transcribe → cleanup → render → ✏️ correction
→ ✅ approve with zero credentials. Real adapters for WhatsApp Cloud API, Sarvam and Gemini are
written; blank keys engage fakes.

Verified: state machine transitions, 4-photo cap, voice-before-photo guard, typed-text fallback,
approve/cancel, webhook parsing for all message types, HMAC signature rejection, EXIF rotation
baked in and stripped on ingest, and the overflow → `tighten()` → re-render retry.

**Live services verified 2026-08-11 (keys landed):**
- **Gemini cleanup — works.** Real call turned messy speech into a headline/body/category, and
  **repaired पचावर → पचेवर from the glossary**, proving the name-accuracy mechanism for real.
- **Gemini audio STT — works.** `GeminiTranscriber` transcribes Hindi audio natively, so the MVP
  needs **one key, not two**. `get_transcriber()` prefers Sarvam if its key exists, else Gemini,
  else the fake — adding Sarvam later switches STT with no other code change.
- **WhatsApp token — valid.** Graph returns 200 for the phone-number id. It is Meta's shared
  **test number (+1 555-665-6800)**, so it can only message numbers registered as test
  recipients in the dashboard.
- **Still unverified:** actually sending/receiving through Cloud API (needs a public webhook and
  a registered test recipient), and Sarvam (no key, deliberately).

**Two bugs the first real calls exposed, both fixed:**
1. `names_used` comes back full of job titles (मंत्री, एसडीएम, ग्राम पंचायत). Learning ran on
   *every* render, so the glossary would have filled with roles-as-names within a week. Learning
   now happens **only after a correction**, filtered by `_looks_like_a_proper_noun`.
2. Gemini editorialises a little — it added भव्य ("grand") to a plain transcript. The prompt
   forbids inventing facts, but adjectives slip through. Watch this on his real notes.

**Milestone 2, templates: done.** All seven categories render. `base.html` is now block-based
(`header` / `banner` / `banner_word` / `main` / `reporter` / `ad`) and `.theme-<category>` on
`#pamphlet` redefines the palette custom properties, so recolouring costs no layout rules.

- News-shaped (extend base, banner word only): `general`, `crime`, `politics`.
- Own layouts: `shraddhanjali` and `badhai` (portrait card, no collage), `mandi_bhav` (price
  table, no photos), `vacancy` (details rows).
- `NewsItem` validates per category: photo categories reject empty photo lists, structured
  categories reject a missing payload. Photos are now 0-4, capped not floored.
- The price table auto-fits as one unit (everything inside it sized in em): 9 crops at 33.7px,
  20 crops at 21.5px, neither overflows.
- **Crime stories now require a second confirm** (`क्या यह पुष्ट है?`) before publishing —
  pitfall #9, tested to prove no image goes out before the confirm.
- The LLM may only choose from `NEWS_CATEGORIES`; anything else falls back to `general`, because
  a voice note cannot carry the structured data a card or table needs.

**Milestone 3, auto-publish: built, entirely unverified against Meta.** ✅ now uploads the PNG to
public storage, publishes to Instagram and the Facebook Page, records a `Publication` per
platform, and replies with a per-platform Hindi status line.

- **Instagram forced a change of plan: the Graph API takes only a public `image_url`, never
  image bytes.** So Supabase Storage is a hard prerequisite for IG, not a later nicety — a
  pamphlet on local disk cannot be published at all. Storage failure fails every platform with
  one clear reason rather than half-publishing.
- IG is two-step: create container → poll `status_code` until FINISHED → `media_publish`.
- Graph returns HTTP 200 with an `error` body about as often as a 4xx, so `_raise_for_graph`
  decodes the body, and classifies rate limits/5xx as transient (retried with backoff, 3
  attempts) versus permission/validation as permanent (never retried).
- One platform failing does not block the other, and an adapter raising an unexpected exception
  is contained rather than losing the draft.
- `Platform.CHANNEL` is recorded as `MANUAL` — never "published". There is no Channels API.

**Distribution is Channel-only right now — his decision, 2026-08-11.** `enable_instagram` and
`enable_facebook` both default **false**, so ✅ uploads nothing and publishes nowhere; it just
records the manual Channel leg and hands him the image. The IG/FB adapters stay written and
tested, dormant behind those flags. `/health` reports `auto_publish_to: []`.

**Milestone 4, ad system: done.** Advertisers carry their own schedule and compose automatically.

- `AdvertiserRecord` = the render creative + slot type, date window, rate. The bot now picks the
  footer by date via `creative_for(day)`; `Bot.advertiser` is only the fallback for unsold days.
- **Rotation is keyed on the date, not a counter.** Several advertisers can pay for the same
  month but there is one footer slot, so they alternate by day — and re-rendering the same day
  after a correction always yields the same advertiser. A block vanishing on a re-render would
  be a billing dispute.
- Rate card renders at pamphlet size so he can send it on WhatsApp. **`describe_reach()` names
  only the channels actually publishing** — while IG/FB are off, the card must not promise them.
  Flip the flags and the card starts advertising them automatically.
- Admin at `/admin`: CRUD, `/admin/schedule?day=`, `/admin/ratecard.png`.

Known gaps:
- **`/admin` has no authentication.** Fine locally, must not be deployed publicly as-is.
- Advertisers are in-memory: they vanish on restart. Needs the `advertisers` table before he
  sells anything real, or he will lose a paying customer's booking.
- **Nothing in the publish path has ever made a real HTTP call.** Every test uses fakes.
  Expect the first live run to surface token-scope and app-review problems, not code bugs.
- The publication log is in-memory; it needs the `publications` table to survive a restart, and
  there is no retry-later job for a FAILED row.
- Card/table categories have **no entry point yet** — nothing but tests constructs them. They
  need the admin (Milestone 4) and the scheduled jobs (Milestone 7).
- Sessions are in-memory: a restart loses in-flight drafts. Acceptable at 5-8/day.
- ~~No idempotency on `message_id`~~ — **done.** `app/whatsapp/dedupe.py` rejects redelivered
  message ids at the webhook, bounded to 2000 ids. Becomes a unique index when the DB lands.
- ~~The pamphlet is a structural clone of the reference~~ — **redesigned 2026-10-29**, see the
  status block below. Still unproven against *real* photos: every render since the redesign has
  used synthetic fixtures.

**Open question for him, not for code:** the advertiser footer composes onto `shraddhanjali`
too, putting a third-party ad under a death notice. On that template the paying party is the
family. Decide whether the footer suppresses there before it ever ships. (Lower stakes since
2026-10-29 — the footer is now off unless a day is actually sold — but still live.)

### Redesign — 2026-10-29

Client review of the first build: *"too much of a replica of the reference ... the font is too
basic, it's like default Hindi font text — makes the whole page dull."* Acted on in full.

- **Reference assets deleted** (`asset/reference/`), on his instruction, so nothing is copied
  from them again. Fixtures are now generated (`app/render/fixtures.py`) with hostile aspect
  ratios and corner marks — if a photo is ever cropped, a corner mark goes missing and the bug
  is visible instead of subtle.
- **New type system**: Rozha One masthead, Anek Devanagari (variable, condensed axis) headlines,
  Mukta body. Anton deleted. Coverage probed, conjuncts re-verified — `क्ष त्र ज्ञ द्व श्री`,
  `द्वि`, `र्क`, `कर्त्ता`, `राष्ट्र` all shape correctly in the new faces.
- **New palette**: maroon + saffron + cream, replacing fire-engine red + pure yellow.
- **Layout**: masthead with gold place-seal; "HEADLINES" band replaced by a dateline carrying a
  category chip; body left-aligned; reporter strip rebuilt with a gold phone pill and brand badge.
- **Photos never crop.** `object-fit: contain` everywhere, including condolence/badhai portraits,
  each over a blurred copy of itself. Collage variants re-specified (3 = one tall left, two
  stacked right).
- **Social icons cut to WhatsApp only** — the other four pointed at accounts that don't exist.
- **Advertiser footer is off by default.** `Bot.build()` no longer defaults to `SAMPLE_ADVERTISER`;
  a pamphlet gets a footer only when an `advertisers` record covers that day.
- **Phone number confirmed**: `9982111841`, in `app/reporters.py`.

Open from this round, for him not for code: **how election advertising is sold.** Sarpanch and
Pradhan elections are live in the belt right now and that is the revenue window, but functionary
ad packages are exactly where editorial credibility gets sold off, and his reputation is the
asset. Needs a decision on format and labelling before the first one runs.

**Next:** Milestone 5 (Next.js web archive) or Milestone 7 (mandi bhav / vacancy scheduled jobs,
which finally give the card and table templates a real entry point). Both need no credentials.

Milestones 1-4 are written but unproven against live services. The moment credentials land, swap
fakes off **one service at a time** and verify each HTTP path separately — a big-bang cutover
will not tell you which leg broke.

**Keep this section current at the end of every milestone.**

## 8. Known pitfalls

1. **Devanagari shaping** — verify conjuncts in the very first screenshot test, using
   `क्ष त्र ज्ञ द्व श्री हिं`.
2. **Playwright cold starts** on free tier — keep the browser warm, reuse contexts.
3. **Text overflow** — test with 40-word and 180-word bodies.
4. **Photo EXIF rotation** — phone photos arrive rotated. Normalise on ingest.
5. **WhatsApp 24-hour window** — fine for the he-initiates loop; scheduled sends need approved
   templates.
5b. **`WA_TOKEN` expiry — hit for real on 2026-08-12.** The token on Meta's API Setup page is
   temporary and dies after 24h. Symptom: everything worked yesterday, today every Graph call
   returns `401 Unauthorized` (both `/messages` and media download) and the bot goes silent
   without being able to report the failure. Fix is a **System User token with expiry Never**.
   `GET /diagnostics` now makes one real authenticated call per service and names this exact
   cause — use it before debugging anything else.
5c. **Gemini free tier is 20 requests/day per project, PER MODEL — hit for real on 2026-11-05.**
   A voice story spends 2 (transcribe + cleanup), so 7-10 stories exhaust it, fewer with
   corrections. Resets midnight Pacific (13:30 IST). Symptom looks number-specific and isn't:
   whoever sends next gets the failure. `/diagnostics` stays green because it only lists models,
   which costs no quota. The chain is now `gemini-2.5-flash` → OpenAI → `gemini-2.5-flash-lite`
   (`first_available` in `app/pipeline/gemini.py`, built in `get_cleaner`/`get_transcriber`).
   OpenAI models were picked on Hindi test notes: `gpt-4o-transcribe` (the two cheaper ones heard
   "नई सड़क" as "नए सरपंच") and `gpt-5.4-mini` (`gpt-4o-mini` and `gpt-4.1-mini` invented
   sentences). Flash-lite editorialises too (added "मील का पत्थर साबित होगी"), so it stays last.
   A failing fallback, even a 401, hands on to the next model. Billing on the Google project
   remains the real fix.
6. **Meta app review** — IG publishing permissions need review, and it takes time. Start early.
7. **Legal exposure** — he owns defamation risk as publisher. Soft confirm in the bot
   (`क्या यह पुष्ट है?`) before publishing anything naming an individual in a crime story.

## 9. Open blockers and questions — raise, don't code around

### MVP scope — the only thing that matters right now

**MVP = WhatsApp in → pamphlet image out.** Nothing else. Decided 2026-08-11.

Needed from him (three items, nothing more):
1. **Meta developer app + WhatsApp Cloud API** → `WA_TOKEN`, `WA_PHONE_NUMBER_ID`. **No app
   review required** — dev mode allows up to 5 test recipient numbers, enough for one reporter.
   Do not confuse this with IG publishing review, which is a different and slower thing.
2. **One Gemini API key** (free tier covers this volume).
3. **A public HTTPS webhook URL** — Meta must reach the server. `ngrok http 8000` for testing.

Second SIM: already procured.

**Cost is a non-issue and has been checked.** ~225 min of audio/month → Sarvam ≈ ₹100-200/month.
Under ₹500/month total. Don't re-raise cost as a reason to avoid these services. **But the Gemini
free tier does NOT cover this volume** — see pitfall 5c; the project needs billing enabled.

**Prefer collapsing STT into Gemini for the MVP.** Gemini 2.x Flash accepts audio natively, so
one call can transcribe *and* clean — one key instead of two. Keep the Sarvam adapter: it was
chosen for Rajasthani-accented Hindi, and name accuracy is what protects his reputation. Compare
both on his real voice notes before settling.

### Review later — explicitly parked, do not treat as blockers

Parked on his instruction, 2026-08-11. Raising these as blockers is noise until he reopens them.

- **All Meta/Instagram/Facebook work** — app review, Page creation, IG professional account,
  `enable_instagram` / `enable_facebook`. Milestone 3 code is written and dormant.
- **Supabase** — only ever required because IG takes a public URL, not bytes. With IG held, the
  MVP needs no object storage. (The *database* need in "Cutting across everything" is separate
  and still real.)
- **Milestone 5, web archive** — parked entirely.
- **Brand identity** — **decided 2026-08-12**: brand `पचेवर एक्सप्रेस`, reporter
  `राकेश व्यास (पत्रकार)`, place `पचेवर`. Lives in `app/reporters.py` as seed data, not
  hardcoded in templates — **the product stays general across reporters**, and
  `reporter_for(wa_id)` is the seam for a second town. **Phone confirmed 2026-10-29:
  `9982111841`**, stored as raw digits in `app/reporters.py`, shown unbroken by
  `Reporter.phone_display`. His photo is at `asset/reporter/rakesh-vyas.png`
  (a real transparent cut-out); a missing file logs a warning and the strip renders without it.
- ~~A Devanagari brand name broke the header (Anton is Latin-only)~~ — **resolved 2026-10-29
  by deleting Anton.** The masthead is Rozha One and the display face is Anek Devanagari, both
  with full Devanagari coverage, verified by cmap probe against
  `पचेवर एक्सप्रेस क्ष त्र ज्ञ द्व श्री हिं ०१२३456789` — zero missing glyphs in Rozha One,
  Anek, Mukta and Khand. **Still check coverage before adopting any new face.**
- **Rate card figures** — the client sets prices, not us. Numbers stay obvious placeholders, and
  the rate card must remain isolated from the pamphlet flow.

**Carrying debt — agreed to fix over time, not now (his call, 2026-08-11):**
no database (everything in memory), no webhook idempotency, no retry-later job, design is a
structural clone, not deployed, reporter cut-out, photo retention policy. Full detail in
"Cutting across everything" above. Idempotency is the one to do first — it breaks live testing.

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
    fixtures.py    synthetic test photos, generated to out/_fixtures/ on demand —
                   deliberately hostile aspect ratios + corner marks, so any crop shows
  pipeline/
    orchestrator.py  Bot — the whole loop; all Hindi copy lives here
    session.py     Draft + DraftState machine, in-memory store
    stt.py         Sarvam Saarika | FakeTranscriber (messy speech, mangled name)
    llm.py         Gemini structured output | FakeCleaner; .tighten() for overflow
    gemini.py      Gemini call with model fallback; first_available() runs the chain
    openai_api.py  OpenAI transcription + JSON completion; any failure hands on
    glossary.py    local proper nouns, injected into the cleanup prompt
  whatsapp/
    client.py      Cloud API (upload->send for images) | FakeWhatsAppClient; HMAC verify
    types.py       parse_webhook() flattens Meta's envelope
    webhook.py     GET verify + POST receive, backgrounded so Meta isn't kept waiting
  publish/
    base.py        Platform / Publication / PublishReport, transient-vs-permanent errors
    storage.py     Supabase Storage | fake — public URL, required by Instagram
    instagram.py   container -> poll -> publish; _raise_for_graph decodes Graph errors
    facebook.py    Page photo post (needs a Page token, not the WhatsApp token)
    publisher.py   retries with backoff, caption builder, PublicationLog
  ads/
    models.py      AdvertiserRecord = creative + slot/dates/rate; SlotType
    repository.py  CRUD + creative_for(day) — date-keyed rotation, stable per day
    ratecard.py    DEFAULT_SLOTS, describe_reach(), render_ratecard()
  admin/routes.py  advertiser CRUD, /admin/schedule, /admin/ratecard.png — NO AUTH
  store/media.py   ingest: EXIF baked in, metadata stripped, downscaled
  templates/
    base.html      full layout + the auto-fit script (window.__fit)
    pamphlet/      one file per category; general.html extends base
    ratecard.html  printable / WhatsApp-shareable advertising rate card
    themes/        news-story themes: akhbaar_leheriya (DEFAULT), akhbaar, cinematic,
                   leheriya; _shared.html = photo grid, justified-layout engine, icons
    partials/      _collage, _ad_footer, _autofit (shared fit script, data-fit-min/max)
    static/css/pamphlet.css   rendered through Jinja so {{ static }} resolves;
                   .theme-<category> redefines the custom properties per category
    static/css/_fonts.css, _ad.css   shared includes (every face declared once)
    static/fonts/  Noto Serif Devanagari + Eczar + Rozha One + Anek Devanagari (variable)
                   + Mukta 400-800 + Noto Sans Devanagari (fallback) — self-hosted
scripts/render_sample.py     --all renders every layout variant to out/
scripts/run_pipeline.py      replays a full bot conversation, no credentials needed
scripts/try_real.py          your own photos + voice note -> pamphlet, no WhatsApp, no deploy
scripts/themes.py            one story through every theme + a contact sheet
tests/                       100 tests, ~90s (render / pipeline / categories / publish / ads / gemini)
asset/reporter/              rakesh-vyas.png — the real cut-out. No reference assets.
out/                         renders, ingested media, _fixtures/, gitignored
```

- Pipeline demo: `.venv/bin/python scripts/run_pipeline.py`
- Layout variants: `.venv/bin/python scripts/render_sample.py --all`
- Serve: `.venv/bin/python -m uvicorn app.main:app --reload`, then `curl localhost:8000/health`
- Tests: `.venv/bin/python -m pytest -q`
- Credentials: copy `.env.example` to `.env`. **A blank key silently engages a fake** —
  `/health` reports exactly which services are live vs faked. Check it before believing a demo.
- `pyproject.toml` drives a uv venv at `.venv/`. Chromium via `playwright install chromium`.
- Photos and fonts are passed to Chromium as absolute `file://` URLs, and the page is served
  from a real temp file rather than `set_content`, so subresources resolve under one scheme.
- **The Playwright browser belongs to the event loop that created it.** The test fixture is
  function-scoped for that reason; a module-scoped one deadlocks. In production the pool starts
  once at app startup and stays warm.
