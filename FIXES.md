# SunNest regression record
Starter 81ca14ec325e2400e839bcc11f130635cc012b86 on Windows Python 3.11.0rc2. FastAPI 0.115.14, Uvicorn 0.32.1, OpenAI 3.73.0, httpx 0.29.0, dotenv 1.2.4 and pytest 9.2.0.
Original four cases all showed PASS. Before production changes, python -m pytest -q --tb=no on the expanded suite yielded 33 failed, 23 passed, 4 warnings (two lifespan deprecations, Starlette/AnyIO and alias metadata). The in-process slot race and unknown tool test already passed.
Checklist: [x] reproduce, [x] delivery, [x] reservations and IST, [x] rules, [x] tools and memory, [x] HTTPS smoke. Extended uptime is unverified.

FastAPI receives WhatsApp-style JSON. SQLite claims the delivery. The agent sends recent messages and the saved profile to an OpenAI-compatible provider, validates tool arguments and renders trusted results. Explicit bookings and discount policy can bypass inference.

## Reproduction and results
Line references below use the starter commit. Run `python -m pytest -v -k test_delivery_race`, substituting the test name in each row. For the historical run, commit 783e4b7 contains the regression tests on unchanged production code. Additional review tests were introduced later.

|Complaint|Original location and cause|Fix|Regression test|Before|After|
|---|---|---|---|---|---|
|1. Duplicate replies|main.py 11,33–41 checked a local set before inference and added the ID afterward|Unique SQLite claim before work|test_delivery_race, test_api|4 calls, duplicate response omitted status|1 call, null reply and lead_status|
|1. Double booking|tools.py 57–65 mutated a worker-local flag|One slot primary key, conditional update inside an immediate transaction|test_workers, test_race|Thread-only test passed, no cross-worker protection by inspection|One winner across two interpreters|
|2. Restart|tools.py 12–13,47–65 reloaded JSON flags|Seed only absent slots and honor existing lead reservations|test_restart|S1 reopened|Still excluded|
|3. Clock|tools.py 41–54 assigned UTC to local time|Attach +05:30 once and compare aware values|test_time, test_expiry|10 AM became 3:30 PM and expired slot remained|10 AM IST, closed at start|
|4. Bill|tools.py 16–19 matched first digit run|Full amount grammar and Decimal scaling|test_bill|3k became 3, ₹4,500 became 4|3000 and 4500|
|5. Sizing|tools.py 27–38 used floor division|True division, decimal rounding then pricing|test_quote|1500 and 3000 yielded 1 and 3|1.7 and 3.3 kW|
|6. Lost details|db.py 45–63, tools.py 68–84 updated a missing row|Insert if absent then merge and evaluate under the same transaction|test_first_save|Name missing|Name persisted|
|6. Tool protocol|agent.py 34–48 answered only call zero|Append one assistant envelope then a result for each ID|test_batch, test_bad_call|Missing second result or exception|Ordered results and structured errors|
|7. Memory|agent.py 14–18 sliced the whole prompt|Keep policy and profile outside history limit|test_memory|First message was user, name absent|System FAQ and name retained|
|7. Claims|agent.py 50–52 forwarded model prose|Only selected FAQ text, templates and verified results leave the server|test_injection|Five unsafe model claims passed through|All five blocked|

### Delivery and transaction boundaries
The claim also inserts the lead. The transaction closes before network I/O. Failed and interrupted claims remain suppressed so retries cannot blindly repeat side effects. A crash after claiming can lose a reply. Inspect processing/failed rows and reconcile messages and visits before contacting the customer. No exactly-once guarantee across the network. Different IDs for one phone can interleave.

### Reservations and restart
Inside BEGIN IMMEDIATE, read the current profile, reject ineligible or previously booked leads and reject absent, expired or unavailable slots. The conditional update and lead change commit together. test_rollback_on_lead_failure injects a failing trigger and proves neither change survives. No new schedule was created. A fresh seed preserves S2 and S4 as blocked. Existing duplicate legacy data would require manual reconciliation. The database file must survive redeployment.

### Qualification and estimates
tools.py 87–99 accepted arbitrary nonempty ownership and timeline values and required a name. test_rules failed for seven months, uncertain ownership, vague timing and an unnamed eligible lead. Evaluate the four README conditions only. Unknown values require clarification. Booked and handed-off states persist. A malformed amount cannot replace a valid bill. Accept whole rupees, including Indian grouping and decimal thousands. Reject fractional rupees and mixed amounts. Round half up to tenths, clamp to 1–10, then multiply by both rates.

### Conversation and safety
Read at most 12 recent messages for inference and keep full API history. Validate field names and types, limit rounds to five, keep tool transcripts within the current request and return errors for malformed calls. Multi-detail English introductions constrain the first turn to the save tool. The model can still misunderstand a fact or miss an introduction. Booking requires an explicit slot selection. Replies use English templates and FAQ lines in file order, so review their mapping when editing the FAQ. Handoff records status only. There is no outbound advisor integration.

### Additional review findings
- db.py 8–11 used a connection context that commits without closing. test_connection_scope failed before the scoped connection change. It now verifies handle closure.
- An intermediate duplicate path read via get_lead, creating a different phone on a mismatched replay. test_replay_cannot_create_another_lead failed before the read-only status lookup and passes now.
- Starter config.py 9 selected a model Groq rejected. The live model list and synthetic tool run verified its replacement. A repeated live run caught skipped saves. Named tool forcing returned HTTP 400. Required mode with a single exposed save schema passed. See test_intro_routes_to_save.
- FastAPI lifespan replaces deprecated startup events. Provider exceptions log only their class and store a retry message. test_failed_and_interrupted_claim covers a timeout and a preexisting processing claim.

## Live discovery — Groq omitted the profile save
At the first successful live check the customer qualified, but a repeat of the same full introduction returned a price response while the lead remained new. The optional tool path in app/agent.py allowed a model to reach a final response without writing fields. The provider's raw tool transcript was not retained. The deterministic double in tests/test_routing.py models this observable failure with an estimate followed by a topic response. It is a simulation, not a verbatim trace.

Reproduce with `python -m pytest tests/test_routing.py -v` at 2af2ca2. The first English-specific rule passed the initial introduction and FAQ control but failed 9 of 11 cases. It missed partial answers, a reworded introduction, a correction, a combined bill and discount question, and non-English input. The revised profile_turn recognizes personal information, standalone amounts, service cities, ownership, timing, correction cues and short answers to previous profile questions. For those turns only, expose the save schema with required mode and ask for explicitly supplied changes. Empty saves do nothing. Re-evaluate the merged profile transactionally. Ordinary FAQ requests retain automatic tool choice. All 11 routing tests now pass.

Run `python -m scripts.check_profiles` with Groq credentials. Five real HTTP detail reads confirmed a complete English introduction and a second profile built in Hinglish, Hindi and Gujarati. A correction from Rs 4,500 to Rs 1,200 changed 5.0 kW to 1.3 kW and qualified to disqualified while preserving name, city, ownership and timeline. The public instance also persisted an English introduction and Gujarati correction under one phone. Two duplicate retries left four messages. This is evidence for these inputs, not a guarantee across all dialects, ambiguous phrasing or provider versions.

## Missing submission landing route
In 38ef002, app/main.py registered /health and the assessment routes but no GET /. Opening the submitted URL returned 404 even though all three public GET checks succeeded. The new test_root_redirects_to_swagger reproduced 404 instead of 307. A relative RedirectResponse now sends browsers to /docs without changing the OpenAPI contract. Run `python -m pytest -q -k root_redirect` to verify both the redirect and the Swagger UI destination. The public HTTPS check followed it to HTTP 200.

## Validation
79 passed, 0 failed, 0 skipped with two dependency warnings (Starlette/AnyIO portal and Pydantic alias metadata). No coverage percentage measured. Original tests, data and README are unchanged. Unit cases cover arithmetic and eligibility. Integration cases use temporary SQLite, a fixed clock, TestClient, mock provider responses, threads and processes. Real checks ran separately via `python -m scripts.smoke`, `python -m scripts.check_profiles` and public HTTPS. See [deployment](DEPLOYMENT.md) and [AI log](AI_USAGE.md).

## Render storage migration
Local file storage would lose writes on an ephemeral web instance. The Docker build now copies only application and seed files. DATABASE_URL selects PostgreSQL, with a locked lead row and a conditional slot update in one transaction. The Render environment requires both storage and inference credentials. Local validation passed 88 Python cases, three browser simulations and a separate PostgreSQL import and concurrency check. The public Render redeployment check passed on 21 December 2026.

## Render persistence evidence, 21 December 2026
[Live service](https://sunnest-solar-agent-7nkv.onrender.com/) and [voice](https://sunnest-solar-agent-7nkv.onrender.com/voice) use private Render Postgres. Release 8bf7a1e booked S3 for a synthetic lead. Render marked its replacement e9e8863 live and the old instance deactivated. GET /leads/{phone} returned the same booked status, S3 and ten messages. Replaying the original booking ID returned a null reply and the history remained at ten. The old local port had no listener and no tunnel process was running. Direct external SQL access was blocked by design. The free database expires on 20 January 2027.
