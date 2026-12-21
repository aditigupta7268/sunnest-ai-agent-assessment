# Development record

## Optional browser voice release

The user requested “Route voice transcripts through the existing message-processing pipeline.” Codex implemented native recognition and playback, identity normalization, the typed fallback and cross-channel tests. Groq remains the same application provider. The first browser check remained on Connecting, so Codex added a microphone timeout and fallback. The first simulated browser harness also omitted the phone field. Initializing its mock inputs fixed that fixture error. The final 88 Python tests and three Node simulations passed. Public browser testing confirmed shared history and the Speaking UI state. Actual recognition and audible playback were not verified. See [VOICE.md](VOICE.md).

## Scope and prompts
The user supplied the assessment brief and starter. Representative exact instructions included “Do not rewrite the application from scratch.”, “Use actual source-code inspection and regression testing to establish correctness.” and “Never hide a blocker or fabricate successful completion.”
Codex wrote and ran the tests, debugged the application, reviewed diffs, configured the deployment and drafted documentation. Groq served as the application inference provider. The user entered the key privately and supplied the GitHub URL. No claim of independent human validation.

## Mistakes and corrections
1. I specified a missing parent for pytest temporary files. The 56 setup errors were environmental. I created the parent and recorded only the clean 33-fail/23-pass run.
2. I assumed the starter Groq model might work. HTTP 404 and the actual model list corrected that. One live run returned 429 after redundant tool rounds and an inappropriate discount handoff. Direct policy handling, explicit slot actions and early completion cut model calls.
3. My initial Windows smoke harness terminated a launcher and hit a locked database during cleanup. Running Uvicorn in a joined thread made the database lifetime explicit.
4. My first duplicate response path could create a lead for a changed sender. A new red test led to a read-only lookup. Another failing test showed SQLite context exit did not close the connection.
5. The first passing Groq run was insufficient evidence of reliable extraction. A repeat missed the save, and forcing a named function failed with HTTP 400. Exposing just the save schema with required mode passed the next live run.
6. Local HTTPS checks required a Windows client and separate verification of the root route.

## Follow-up on live Groq omissions
The user requested “Verify partial details, complete introductions, corrections to existing details, and multilingual inputs.” My first routing rule coupled an English self-introduction with billing or timeline terms. That was too narrow. I modeled the observed missing write with a mocked estimate-only path. This was a reconstruction of the failure mode, not a captured provider transcript. At 2af2ca2 nine new cases failed and two passed. Codex generalized routing by field cues and dialogue context, isolated extraction from FAQ handling and added a real-provider HTTP check. The final 78-test suite passed. Five local live reads and two public live reads confirmed the stored values. Input recognition still depends on cues and the provider. Replies are templated in English.

## Public URL follow-up
The user reported a 404 and asked Codex to test /health, /docs and /leads before changing platforms. My earlier checks had missed the base path itself. All three paths returned 200 and only / returned 404. Codex reproduced this in a failing TestClient case, added a relative redirect, ran the full suite (79 passed), restarted the existing two workers and verified the public redirect, persisted profile, real Groq qualification, slot listing, discount refusal and duplicate handling. No migration or paid service was needed. A point-in-time smoke test cannot establish continuous 24-hour availability.

## Initial record
OpenAI Codex inspected the Windows starter and README, initialized Git and configured isolation. User prompts included “Preserve the original starter code in Git before modifying production files.” and “Create failing regression tests.” All work here is AI-assisted. No manual user verification assumed.

## Render migration
Codex retired the local hosting setup, added a Docker Blueprint and implemented a PostgreSQL backend with SQLite retained locally. Tests used an isolated PostgreSQL server and synthetic imports. Codex deployed the free Render Blueprint and verified the public API after instance replacement. The old local server and tunnel were off.

## Render persistence evidence, 21 December 2026
[Live service](https://sunnest-solar-agent-7nkv.onrender.com/) and [voice](https://sunnest-solar-agent-7nkv.onrender.com/voice) use private Render Postgres. Release 8bf7a1e booked S3 for a synthetic lead. Render marked its replacement e9e8863 live and the old instance deactivated. GET /leads/{phone} returned the same booked status, S3 and ten messages. Replaying the original booking ID returned a null reply and the history remained at ten. The old local port had no listener and no tunnel process was running. Direct external SQL access was blocked by design. The free database expires on 20 January 2027.
