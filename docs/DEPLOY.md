# Deploying for the ten-day trial

Goal: he can use the bot tomorrow morning without your laptop being open.

Verified locally before writing this: the image builds, boots in ~10s, renders in
0.3–1.0s, and sits at **~195MB against a 512MB cap** with no errors. Free tier is
genuinely enough.

---

## 1. Push the repo to GitHub

Render deploys from a repo. `.env` is gitignored — check it is not staged:

```bash
git status --short | grep -c '\.env$'   # must print 0
```

## 2. Create the service

1. render.com → **New** → **Blueprint**, point it at the repo. It reads
   `render.yaml`.
2. Render will ask for the five secrets marked `sync: false`. Paste the same
   values as your local `.env`: `WA_TOKEN`, `WA_PHONE_NUMBER_ID`,
   `WA_VERIFY_TOKEN`, `WA_APP_SECRET`, `GEMINI_API_KEY`.
3. First build takes ~10 minutes — it installs Chromium.

You get a URL like `https://pamphlet-bot.onrender.com`.

## 3. Point Meta at it

Meta dashboard → WhatsApp → Configuration → Edit webhook:

- Callback URL: `https://<your-service>.onrender.com/webhook`
- Verify token: the same string as `WA_VERIFY_TOKEN`
- Subscribe to the **messages** field (separate step, easy to miss)

Verify with `curl https://<your-service>.onrender.com/health` — it should report
`whatsapp: false` under fakes, meaning the real client is live.

## 4. Keep it warm

**This is the one thing that decides whether the trial feels usable.**

Render's free plan spins the container down after ~15 minutes of no traffic. He
posts news in bursts with hours in between, so without this he would hit a cold
container almost every time: roughly a minute before `📸 फोटो मिलीं` comes back,
and any half-finished draft gone.

Set up a free pinger — cron-job.org, UptimeRobot, or similar:

- URL: `https://<your-service>.onrender.com/health`
- Interval: every 10 minutes

At 10-minute intervals that is ~4,300 requests/month and keeps the service up
for ~720 hours, inside Render's free 750 instance-hours.

## 5. Check the credentials actually work

```bash
curl https://<your-service>.onrender.com/diagnostics
```

`/health` only reports whether a key is *present*. `/diagnostics` makes one real
authenticated call per service, so a dead credential shows up here instead of
silently failing on the reporter's next message.

**`WA_TOKEN` expiry is the trap.** The token on the API Setup page is temporary
and dies after 24 hours — everything works, then stops overnight with
`401 Unauthorized` on both `/messages` and media download.

Get a permanent one:

1. business.facebook.com → **Business Settings** → **Users** → **System Users**
2. Add a system user (Admin), then **Add Assets** → your app → full control
3. **Generate New Token** → your app → tick `whatsapp_business_messaging` and
   `whatsapp_business_management`
4. Expiry: **Never**
5. Paste into Render → Environment → `WA_TOKEN`

## 6. Watch it

```bash
# Render dashboard → Logs, or:
curl https://<your-service>.onrender.com/health
```

Every inbound message logs `inbound <kind> from <sender>`. A redelivered message
logs `duplicate <id> — ignored`, which is the idempotency guard doing its job.

---

## Known limits of this setup

- **Drafts are in memory.** Any restart — deploy, spin-down, crash — loses
  in-flight photos. He resends. Acceptable for a trial; fix with the database
  before it becomes routine.
- **Ephemeral disk.** `out/` is wiped on restart. Harmless today because the
  pamphlet is sent immediately, but there is no archive.
- **One reporter.** Meta's test number only messages registered test recipients.
  Adding a second reporter means registering their number too.

## If the free tier turns out to be too slow

The next step up is a small always-on VPS (~₹400–500/month) which also gives you
somewhere to run Postgres. Don't buy it until the trial shows you need it.
