# Run and recover SunNest

## Voice release

[Voice interface](https://jack-mario-june-cache.trycloudflare.com/voice) shares the running API and sunnest-assessment.db. The existing worker command serves app/voice.html directly. No new service or credential is needed. Keep HTTPS and browser microphone permissions enabled. The worker log for this release is .tmp/voice.log. The public voice page and cross-channel typed fallback were verified on 18 December 2026. See [VOICE.md](VOICE.md) for the physical microphone and speaker checklist. The temporary hostname and availability limitations below still apply.

Verified on 18 December 2026 IST. [Public API](https://jack-mario-june-cache.trycloudflare.com) · [Health](https://jack-mario-june-cache.trycloudflare.com/health) · [Swagger](https://jack-mario-june-cache.trycloudflare.com/docs). The root redirects to Swagger. Use /health for reachability.

## Root redirect release
The base path alone returned 404. Health, Swagger and the lead list returned 200 before the change. The existing tunnel therefore stayed in place. After restarting both workers with the same persistent sunnest-assessment.db, GET / followed the redirect to /docs with HTTP 200. GET /health, /docs and /leads all returned 200 again. GET /leads/{phone} retained the previous synthetic correction and four messages. A fresh public POST /webhook/message conversation with Groq saved a qualified 3.3 kW lead, listed four free visits and refused a discount. Three replays returned null replies. The list included the new lead and detail returned exactly six messages. The release added no test bookings.

The worker log for this release is .tmp/root.log. A temporary Windows idle-sleep prevention request started at approximately 14:13 IST on 18 December for 26 hours. This leaves the saved power plan unchanged. Keep the machine plugged in with the lid open and network connected, free disk space and check the URL throughout the evaluation window. This request does not survive a restart or override explicit sleep. The tunnel has no uptime guarantee.

## Windows setup
From the repository root in PowerShell, with Python 3.11 or 3.12 installed, run

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
.venv\Scripts\python -m pytest -v
.venv\Scripts\python -m scripts.smoke
```

Set LLM_BASE_URL to https://api.groq.com/openai/v1, LLM_MODEL to openai/gpt-oss-120b and LLM_API_KEY privately. DB_PATH defaults to sunnest.db. The live script uses a temporary database, actual provider quota and the supplied S1 slot. It needs that date to still be in the future. Offline tests freeze time. Never commit the local environment or an assessment database.

## Public host and recovery
Already running on this Windows machine. For a restart, check existing processes first. Use these commands in separate PowerShell windows only when the corresponding service is down.

```powershell
$env:DB_PATH='sunnest-assessment.db'
.venv\Scripts\python -B -m uvicorn app.main:app --host 127.0.0.1 --port 18761 --workers 2 --no-access-log
```
```powershell
Invoke-RestMethod http://127.0.0.1:18761/health
.tmp\cloudflared.exe tunnel --no-autoupdate --protocol quic --url http://127.0.0.1:18761
```

The verified local client lives under ignored .tmp. For a fresh clone, install [Cloudflare's client](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) and use cloudflared on PATH. A replacement Quick Tunnel creates a different hostname. Wait for DNS and check /health, /docs and /leads before sharing the replacement. Restarting only Uvicorn leaves a running tunnel intact. For the starter terminal client, use port 8000 instead and run python scripts/chat.py +910000000001.

Keep Windows powered, awake and online for 24 hours after submission. Disable sleep and hibernation while plugged in for that period, avoid lid-close sleep and scheduled restarts, then restore personal settings. Keep both processes alive and retain the same database path. Monitor free disk space, provider quota, .tmp/release.log and .tmp/quic.log. The drive filled during development. Free space before relying on uptime. There is no service supervisor, SLA or verified 24-hour run. This setup exposes unauthenticated lead and message endpoints as required. Use only synthetic data. Stop the tunnel after evaluation. Production would require webhook authentication, access control, rate limits, backups and a managed host.

## Docker alternative
```powershell
docker build -t sunnest-agent .
docker volume create sunnest-data
docker run --name sunnest --restart unless-stopped --env-file .env -e DB_PATH=/data/sunnest.db -v sunnest-data:/data -p 127.0.0.1:8000:8000 sunnest-agent
```
The two workers must share the same local file. Keep the volume on replacement. Do not run separate replicas with independent SQLite files. Docker Desktop returned HTTP 500 from its engine and free space was critically low. No image build or container run verified.

## Routing release
Run `.venv\Scripts\python -B -m scripts.check_profiles` for five synthetic real-provider checks in a disposable local database. After deploying the routing update, the public service stored Asha in Vadodara with own roof, Rs 3,000 and three months. A Gujarati correction reduced the bill to Rs 1,200 and changed the status to disqualified. Both retries returned null replies. Four history entries remained and no slot was taken. The assessment database now contains this synthetic lead. Current worker diagnostics are in .tmp/routing.log.

## Evidence
Local Uvicorn and live Groq verified a 3000-rupee lead, 3.3 kW estimate, Rs 181,500–214,500 range before subsidy, warranty, discount refusal, S1 and replay suppression. The public Windows HTTPS check used a separate smoke database. Five messages and five duplicate deliveries produced exactly ten history rows. The synthetic customer booked S6 at 5 PM IST. Both workers restarted, the lead still had S6 and replay returned a null reply with booked status. The final release switched to sunnest-assessment.db. Health returned true, docs returned HTTP 200 and the list started empty. No assessment inventory was consumed by that smoke run.
