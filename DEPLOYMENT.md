# Render deployment

The prior laptop-hosted deployment is retired. No replacement URL has been verified yet. Do not submit an old link.

## Free assessment configuration

Use the repository's render.yaml Blueprint on main. It requests one Free Docker web service and one Free Render Postgres instance in Singapore. Render injects DATABASE_URL from the database over its private network. Supply GROQ_API_KEY privately in Render when prompted. Never paste it into chat or Git. The default model is openai/gpt-oss-120b. The local LLM_API_KEY alias is still supported.

The Dockerfile installs requirements.txt and starts Uvicorn on 0.0.0.0 using PORT. One worker is configured for the free instance. GET /health is the health check, / redirects to /docs and /voice uses same-origin HTTP requests to /webhook/message. There is no WebSocket server. The optional CLI uses SUNNEST_URL to select a remote host.

Free web services sleep after 15 idle minutes. A cold start can delay the next request. Free Render Postgres expires after 30 days. Export or migrate before expiry. This configuration is for evaluation only. See [Render free limits](https://render.com/docs/free). Use synthetic data only because the assessment lead endpoints have no authentication.

## Data and verification

Local development uses SQLite if DATABASE_URL is absent. On Render the application refuses to start without a database URL and provider key. Initialization seeds missing calendar rows only. Never place SQLite files in the image. The original slot dates are fixed and expired visits are rejected.

For an existing SQLite import, stop writes, back up the source, initialize the PostgreSQL schema and run python -m scripts.import_sqlite PATH_TO_BACKUP from a trusted environment with private destination access. The import requires empty lead, delivery and message tables. It preserves blocked slots and advances the message sequence. Do not publish the source file or credentials. The Blueprint disables public database connections.

Run python -m pytest -q and node --test tests/voice_browser.test.cjs. For a disposable integration test install pgserver in the test environment only and run python -m scripts.check_postgres. This exercises SQLite import, booking contention, duplicate claims, message ordering and initialization. It does not verify the hosted service.

After deployment, verify /, /docs, /health, /voice and /leads. Submit a fresh synthetic profile and a booking via POST /webhook/message. Check /leads/{phone} and retry the same message ID. Restart the web service and verify the same reservation, history and duplicate suppression. Confirm that the laptop server is stopped before reporting the public URL.
