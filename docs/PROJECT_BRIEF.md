# Project Brief — Hindi Local News Pamphlet Publishing System

> Paste this whole file as the opening message to a fresh Claude Code session, then say:
> *"Read this brief. Ask me anything unclear, then scaffold the repo and start with Milestone 1."*

---

## 1. Who I am and how I work

I'm an AI/Backend engineer with ~2.5 years experience — production GenAI systems, LangGraph
multi-agent orchestration, GraphRAG, hybrid retrieval (OpenSearch/Neo4j/Postgres), Temporal.
I'm comfortable with Python, FastAPI, async, Docker, React/TypeScript.

**How to work with me:**
- Be direct. Skip preamble and flattery.
- Give me copy-paste-ready code, not pseudocode or sketches.
- Iterate in small pieces. Don't dump 800 lines and hope.
- Push back if a decision I've made is wrong. Don't just implement it.
- Don't over-explain things I already know (async Python, REST, Docker, SQL).

**⚠️ Instruction protocol — follow this on every single step:**

This is a side project I work on in gaps, so I lose context between sessions. After every
chunk of work, end your message with a short block in exactly this shape:

```
── WHAT I DID ──
<2-4 bullets, files touched>

── WHAT YOU DO NOW ──
<numbered, literal commands to run or clicks to make — no "configure your env", tell me
 the exact command and the exact expected output>

── HOW TO VERIFY ──
<what I should see if it worked, and the most likely failure + its fix>

── NEXT ──
<the single next step, one line>
```

Never assume I've done a manual setup step. If a step needs an API key, an account, a
purchase, or a dashboard click, **stop and tell me explicitly** rather than writing code
that assumes it exists. Anything that needs my action outside the terminal — Meta dashboard,
buying a SIM, Supabase console — gets called out as a **BLOCKER** in its own line.

Work one milestone at a time. Don't start the next milestone until I say the current one works.

---

## 2. The client

A local Hindi news reporter covering a town and surrounding villages in Rajasthan
(Malpura–Todaraisingh belt, Tonk district). He writes for a reputed Hindi daily.

**Who he is:**
- Well known locally, strong offline reputation and network. New only to digital.
- Wants a **personal public brand** — not the newspaper's brand.
- End goal: eventually retire from the newspaper and run his own operation.

**His current workflow (which we are replacing):**
1. Types Hindi on a computer in **Chanakya font using 4cLipika** (legacy non-Unicode input)
2. Runs it through a Unicode converter
3. Emails the text to himself
4. Copy-pastes it into the newspaper's app (fields: title, body, image attachments)

**Technical constraints — these are hard constraints, not preferences:**
- Not tech savvy. Knows WhatsApp fluently and nothing else.
- Cannot be asked to install/learn a new app.
- Can type Hindi on Gboard, but **not long paragraphs**.
- Phone: Moto G series Android. Adequate, not powerful.
- Has a personal Facebook profile (100+ friends) and a near-inactive personal Instagram.

**Volume:** 5–8 news items/day, occasionally up to 10.

**Photos:** Shot on his phone, or forwarded by contacts on the ground, or sent by people
who want their own news published. Arrive via WhatsApp, arbitrary aspect ratios and quality.

---

## 3. What we're building

A system that turns a voice note + photos into a branded single-image news pamphlet,
and publishes it across WhatsApp, Instagram, Facebook, and a web archive.

**Reference output:** a vertical pamphlet image. Structure top to bottom:
- Red banner strip: tagline + brand name ("MALPURA UPDATE NEWS")
- Date line in Hindi (`11 अगस्त 2026, मंगलवार (मालपुरा)`)
- Large "HEADLINES" wordmark band
- Photo collage (1–4 photos, layout varies by count)
- Headline in a red box, large yellow/white Devanagari text
- Body text, white on dark navy
- Reporter's photo, social icons, name + designation + phone
- **Advertiser footer block** (this is paid inventory — a real revenue slot)

---

## 4. Locked architecture decisions

These were reasoned through already. Don't relitigate unless you see a real problem.

### 4.1 Input surface = WhatsApp bot, voice-first

He already sends voice notes forty times a day. That's zero new skill.

Flow: he sends photos → sends a voice note → bot transcribes → LLM formats →
bot returns rendered pamphlet → he replies ✅ or ✏️ with a spoken correction.

- **WhatsApp Cloud API** (Meta), not a browser-automation library. Legit and free at our volume.
- ⚠️ **The bot needs a phone number separate from his personal WhatsApp.** Buy a cheap
  second SIM. Flag this early — it's a procurement blocker, not a code problem.
- Gboard Hindi typing is the *fallback* for short corrections, not the primary path.

### 4.2 Pamphlet rendering = HTML/CSS → Playwright screenshot

**Why a real browser engine is mandatory here:** Devanagari requires proper text shaping —
repositioning matras, conjuncts (क्ष, त्र, द्व), correct shirorekha joins. Chromium's HarfBuzz
does this correctly.

Rejected alternatives (do not suggest these):
- **Pillow/PIL** — hand-rolled line breaking, mangles conjuncts
- **Satori / @vercel/og** — weak complex-script shaping, subtly wrong output
- **resvg / SVG rasterizers** — font embedding and shaping pain

Render spec:
- Jinja2 templates → Playwright (Chromium) → `element.screenshot()`
- Output **1080×1920**, `device_scale_factor=2`
- Font: **Noto Sans Devanagari** (400/700/900), self-hosted, not from a CDN
- We are Unicode end-to-end. The Chanakya/4cLipika pipeline disappears entirely.

### 4.3 Accounts — new brand assets, not personal profiles

- **New Facebook Page** under his brand name. Required regardless: the Instagram Graph API
  only publishes to a Business/Creator account linked to a Facebook Page. Personal profiles
  have no publishing API.
- **New Instagram professional account**, linked to that Page.
- **WhatsApp Channel** as the brand broadcast asset (unlimited followers, he's sole admin).
- His personal FB profile + existing WhatsApp groups are the *seeding mechanism*, not the asset.

### 4.4 Distribution reality check

- **WhatsApp Groups**: 1024 member cap, no legitimate API. Manual only.
- **WhatsApp Channels**: no publishing API either. He forwards the image — one tap, a gesture
  he already knows. Don't fight this; design around it.
- **Instagram + Facebook Page**: fully automatable via Meta Graph API.

So: auto-publish to IG + FB, hand him the image for the WhatsApp Channel.

### 4.5 Growth loop

Put the WhatsApp Channel invite link in the pamphlet footer. Every forwarded image
becomes a recruitment ad. Costs nothing.

---

## 5. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| API | FastAPI (async) | |
| Templates | Jinja2 | |
| Render | Playwright + Chromium | needs ~1GB RAM |
| DB | Supabase Postgres (free tier) | |
| Storage | Supabase Storage | pamphlets, source photos, ad creatives |
| STT | Sarvam AI (Saarika) | better than Whisper on Hindi + Rajasthani accent |
| LLM | Gemini 2.x Flash | generous free tier, good Hindi |
| Messaging | WhatsApp Cloud API | |
| Social | Meta Graph API | IG + FB Page |
| Web archive | Next.js on Vercel | |
| Queue | Postgres-backed simple queue | do NOT add Celery/Redis at this volume |
| Hosting | Render or Railway free tier | ~₹500/mo VPS later if cold starts annoy |

Everything runs on free tiers at 10 items/day. Don't over-engineer for scale that isn't coming.

---

## 6. Data model (starting point — refine as needed)

```
reporters      id, name, designation, phone, photo_url, brand_name, tagline,
               whatsapp_channel_link, socials

news_items     id, reporter_id, status(draft|approved|published),
               raw_transcript, headline, body, location_tag, category,
               template_key, created_at, published_at

media          id, news_item_id, storage_path, order_index, width, height

advertisers    id, name, tagline, phone, address, logo_url, theme_json,
               slot_type(footer|full|sponsor), active_from, active_to, rate

renders        id, news_item_id, advertiser_id, format(pamphlet|reel|story),
               storage_path, rendered_at

publications   id, render_id, platform(instagram|facebook|channel|web),
               external_id, status, error, published_at

glossary       id, reporter_id, term_devanagari, aliases[], type(person|place|org)
```

---

## 7. Template system

**Categories** (each is a template variant, sharing a base layout):
- `general` — standard news
- `crime` — accident/crime (darker palette, different header)
- `politics` — events, functionary coverage
- `shraddhanjali` — condolence card (**high revenue**, most-shared format in rural WhatsApp)
- `badhai` — birthday/anniversary/congratulation card (**paid**)
- `mandi_bhav` — daily crop prices (auto-generated, no reporter effort)
- `vacancy` — job/exam alerts

**Photo collage variants** — CSS grid, selected by photo count (1/2/3/4).
Use `object-fit: cover` + `object-position: center`. The reference sample is the
3-photo variant: two stacked left, one tall right.

**Text auto-fit — this is the part that will actually bite you.**
A 60-word story and a 140-word story cannot share a font size. Implement a binary-search
auto-fit inside the page: inject text, measure `scrollHeight`, step font size down until it
fits the bounds, clamp at a floor. If it still overflows at the floor, send it back to the
LLM to tighten the prose — never let the layout break. ~15 lines of JS in the template.

**Ad block is a separate template partial**, rendered from an `advertisers` record.
Design each advertiser's block once, store it, compose it into every pamphlet.
He must never touch image editing to place an ad. That's the entire point.

---

## 8. Bot conversation flow

```
He sends photos        → bot stores, replies "📸 3 फोटो मिलीं"
He sends voice note    → transcribe → clean up → render
Bot sends pamphlet     → "✅ पोस्ट करें  |  ✏️ बदलाव  |  🗑️ रद्द"
✅  → publish to IG + FB, return final image for the Channel
✏️  → he speaks/types the correction → re-render → repeat
```

Keep all bot copy in Hindi. Keep it to 2–3 buttons per message — no menus, no commands to memorise.

**Name accuracy is make-or-break.** Transcription will mangle local proper nouns
(Pachewar, Malpura, Kanhaiyalal Chaudhary, sarpanch names). Maintain the `glossary` table
and inject it as context into the LLM cleanup step. Auto-add any name he corrects.
Getting a sarpanch's name wrong in public is the kind of error that costs him reputation.

---

## 9. Publishing pipeline

- **Instagram**: Graph API two-step — create media container, then publish. Handle the
  async container-ready poll.
- **Facebook Page**: photo post with caption.
- **Reels / Shorts** (later milestone): same photos + Ken Burns pan + Hindi TTS voiceover
  → 20s vertical MP4 via ffmpeg. Reels reach non-followers; static posts don't. This is how
  the young rural audience is actually reached.
- **Web archive**: every pamphlet also becomes an indexable page with the Hindi text.
  Builds a permanent owned asset, and is the path to Google News + AdSense later.

---

## 10. Ad system — this is the business case

He currently sells ads for the newspaper and gets a **meagre commission**; the paper keeps the
rest. On his own channel he keeps everything. This is why he'll tolerate a new workflow.

Expected advertisers: proprietors, computer institutes, coaching centres, hospitals,
colleges, and functionaries (sarpanch, panchayat members, eventually the MLA).

Revenue slots to support:
- **Footer slot, monthly rate** — recurring, predictable (the reference sample has exactly this)
- **Full-pamphlet sponsor** — single day or event
- **Paid shraddhanjali / badhai cards** — pure template work, zero reporting effort
- **Functionary packages** — development-work coverage, campaign periods

Build an admin view where I can add an advertiser, upload a logo, set a date range, and have
their block auto-compose into every pamphlet in that window. Also generate a printable
one-page **rate card** — he's a salesman already, he just needs the product defined.

⚠️ Flag for the client conversation, not for code: functionary packages are where editorial
credibility gets sold off, and his reputation *is* the asset.

---

## 11. Build order

**Milestone 1 — the loop.** WhatsApp bot receives photos + voice note → transcribe → LLM
cleanup → render ONE template → send image back. Nothing else. Ship it, watch him use it
for ten days.

**Milestone 2 — templates + glossary.** All category variants, collage variants, auto-fit,
glossary-backed name correction.

**Milestone 3 — auto-publish.** IG + FB Page via Graph API, publication tracking, retries.

**Milestone 4 — ad system.** Advertiser CRUD, slot scheduling, footer composition, rate card.

**Milestone 5 — web archive.** Next.js, SEO, sitemap, Hindi text indexed.

**Milestone 6 — reels.** ffmpeg pipeline, Hindi TTS, IG Reels + YouTube Shorts.

**Milestone 7 — zero-effort recurring content.** Daily mandi bhav, vacancy/exam alerts.
This is what makes the channel a daily habit on days with no news.

I want all of it built. But sequence it this way — the input step is the one that can
invalidate everything downstream, so it gets validated first.

---

## 12. Known pitfalls

1. **Devanagari shaping** — the whole reason for Chromium. Verify conjuncts render correctly
   in the very first screenshot test. Set up a visual test with a string containing
   क्ष त्र ज्ञ द्व श्री हिं.
2. **Playwright cold starts** on free tier — keep the browser instance warm, reuse contexts.
3. **Text overflow** — the auto-fit above. Test with 40-word and 180-word bodies.
4. **Photo EXIF rotation** — phone photos arrive rotated. Normalise on ingest.
5. **WhatsApp 24-hour window** — bot-initiated messages outside it need approved templates.
   For our loop (he initiates) this is fine, but scheduled sends need template approval.
6. **Meta app review** — IG publishing permissions need review. Start this early, it takes time.
7. **Second phone number for the bot** — procurement blocker, raise on day one.
8. **Employer conflict** — he still works for the newspaper. Publishing the same reporting on
   his own channel may breach exclusivity norms. Not a code issue, but it can kill the project.
9. **Legal exposure** — as publisher he owns defamation and crime-reporting risk directly.
   Add a soft confirm in the bot ("क्या यह पुष्ट है?") before publishing anything naming an
   individual in a crime story.

---

## 13. Open questions to raise with me

- Do we support multiple reporters eventually (franchise the system to other towns)?
- Should approval happen on WhatsApp only, or is a minimal web admin worth it for me?
- Do we watermark photos sent in by the public?
- Retention policy for source photos (storage cost at scale)?

---

## 14. First task

Ask me anything unclear above — all of it at once, not one question at a time.

Then, and only then:
1. Scaffold the repo structure and tell me what you created and why.
2. Get Playwright rendering the reference pamphlet layout from hardcoded sample Hindi text
   and the three sample images in `asset/reference/`.
3. Show me the PNG inline.

Layout fidelity to the reference sample matters — get the pamphlet right before wiring the bot.
There is a reference image at `asset/reference/sample.jpeg`. Look at it before writing CSS.

Use the instruction protocol from section 1 at the end of every message.