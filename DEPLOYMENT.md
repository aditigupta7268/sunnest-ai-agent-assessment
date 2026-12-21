# Render deployment

[Public base](https://sunnest-solar-agent-7nkv.onrender.com/) · [Swagger](https://sunnest-solar-agent-7nkv.onrender.com/docs) · [Health](https://sunnest-solar-agent-7nkv.onrender.com/health) · [Voice](https://sunnest-solar-agent-7nkv.onrender.com/voice)

Verified 21 December 2026 with the laptop server stopped. Render reports the free Singapore PostgreSQL database expires **20 January 2027 at 11:13 IST**. The web service hostname does not depend on the laptop. Availability depends on the service, database, free quotas and Groq. No continuous 24-hour observation is claimed.

The deployment started with clean assessment data. The prior local file contained three synthetic profiles and no customer bookings and was retained locally. Public smoke testing created a synthetic booking for S3 and ten messages from five turns. Each duplicate returned a null reply. The approved FAQ, price calculation, voice-prefixed slot request and discount refusal passed. No public database access is required.

## Free assessment configuration

Use the repository's render.yaml Blueprint on main. It requests one Free Docker web service and one Free Render Postgres instance in Singapore. Render injects DATABASE_URL from the database over its private network. Supply GROQ_API_KEY privately in Render when prompted. Never paste it into chat or Git. The default model is openai/gpt-oss-120b. The local LLM_API_KEY alias is still supported.

The Dockerfile installs requirements.txt and starts Uvicorn on 0.0.0.0 using PORT. One worker is configured for the free instance. GET /health is the health check, / redirects to /docs and /voice uses same-origin HTTP requests to /webhook/message. There is no WebSocket server. The optional CLI uses SUNNEST_URL to select a remote host.

Free web services sleep after 15 idle minutes. A cold start can delay the next request. Free Render Postgres expires after 30 days. Export or migrate before expiry. This configuration is for evaluation only. See [Render free limits](https://render.com/docs/free). Use synthetic data only because the assessment lead endpoints have no authentication.

## Data and verification

Local development uses SQLite if DATABASE_URL is absent. On Render the application refuses to start without a database URL and provider key. Initialization seeds missing calendar rows only. Never place SQLite files in the image. The original slot dates are fixed and expired visits are rejected.

For an existing SQLite import, stop writes, back up the source, initialize the PostgreSQL schema and run python -m scripts.import_sqlite PATH_TO_BACKUP from a trusted environment with private destination access. The import requires empty lead, delivery and message tables. It preserves blocked slots and advances the message sequence. Do not publish the source file or credentials. The Blueprint disables public database connections.

Run python -m pytest -q and node --test tests/voice_browser.test.cjs. For a disposable integration test install pgserver in the test environment only and run python -m scripts.check_postgres. This exercises SQLite import, booking contention, duplicate claims, message ordering and initialization. It does not verify the hosted service.

After deployment, verify /, /docs, /health, /voice and /leads. Submit a fresh synthetic profile and a booking via POST /webhook/message. Check /leads/{phone} and retry the same message ID. Restart the web service and verify the same reservation, history and duplicate suppression. Confirm that the laptop server is stopped before reporting the public URL.

## Render persistence evidence, 21 December 2026
[Live service](https://sunnest-solar-agent-7nkv.onrender.com/) and [voice](https://sunnest-solar-agent-7nkv.onrender.com/voice) use private Render Postgres. Release 8bf7a1e booked S3 for a synthetic lead. Render marked its replacement e9e8863 live and the old instance deactivated. GET /leads/{phone} returned the same booked status, S3 and ten messages. Replaying the original booking ID returned a null reply and the history remained at ten. The old local port had no listener and no tunnel process was running. Direct external SQL access was blocked by design. The free database expires on 20 January 2027.
