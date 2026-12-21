# SunNest interview walkthrough

Use the failing example first, then explain the boundary that now enforces the rule. Run python -m pytest -v -k test_workers to demonstrate the cross-process invariant.

### 1. Architecture
Business logic spread between prompts and code encouraged inconsistent decisions. FastAPI owns HTTP, SQLite owns state, tools own rules and the agent coordinates. This keeps the starter intact.

**Replace with a workflow engine?** Only if branching outgrows these small functions.

### 2. Request path
The webhook called the provider before securing the request. Validate, claim, append input, load context, run tools, persist output and finish. The claim precedes side effects.

**Queue it instead?** A queue helps slow jobs but requires asynchronous delivery semantics.

### 3. Tool selection
A model could answer a complete introduction without saving. Schemas describe allowed operations. A detailed introduction requires the save schema first. Other turns allow automatic selection.

**Why not always force save?** FAQ questions contain no customer details.

### 4. Duplicate replies
The set was updated after inference. Insert the ID first so competing handlers cannot both start.

**Could we mark it afterward?** That leaves the full network wait exposed.

### 5. Idempotency
Repeated delivery repeated effects. A replay returns null and current status with no second model call.

**Cache the original text?** A sender could deliver that text twice.

### 6. Race condition
Two readers could see the same free flag. Check and change the slot under a transaction, including the lead update.

**Would a sleep help?** It changes timing without making the operation atomic.

### 7. Workers
Each process held its own Python objects. Use the same database file as a shared authority.

**Why not a lock?** A threading lock protects one process.

### 8. Uniqueness
Separate lookups did not reserve an ID. A primary key and ON CONFLICT DO NOTHING elect one claimant by affected row count.

**Why not SELECT first?** Both readers can see absence.

### 9. Transactions
Two customers could choose the same opening. BEGIN IMMEDIATE serializes writers before eligibility and availability checks. The conditional update requires a free row.

**Why not hold it through inference?** Slow I/O blocks unrelated writes.

### 10. Atomicity
A failed lead write could leave inconsistent state. Update both tables inside one transaction. A trigger-induced failure verifies rollback.

**What about HTTP delivery?** SQLite cannot roll back a remote message.

### 11. Persistence
Restart reloaded the original calendar. Seed absent rows and use a persistent DB path, preserving prior reservations.

**Why not edit JSON?** Concurrent file updates require separate locking and recovery.

### 12. Five-hour-thirty offset
The code treated an IST wall time as UTC. Attach the local offset once so 10 AM stays 10 AM.

**Could we store UTC?** Yes, convert once on ingestion and back for display.

### 13. Aware time
Naive UTC comparisons mixed conventions. Use aware local start and now, rejecting equality and past times.

**Why fixed offset?** It fits this modern Indian schedule. Use zoneinfo for multiple regions.

### 14. Bill grammar
First digit matching truncated commas and suffixes. Match the entire value and scale with Decimal. Ambiguity triggers clarification.

**Why not strip all punctuation?** It could turn two amounts into one.

### 15. Sizing
Floor division discarded the fractional kW. Divide by 900, round half up, clamp, then multiply by each price bound.

**What does 1500 yield?** 1.7 kW, Rs 93,500–110,500.

### 16. Qualification
Any nonempty timeline or unknown ownership could qualify. Require a supported city, affirmative ownership, bill at least 1500 and installation within six months. The name supports personalization.

**What if timing is unclear?** Ask again instead of offering visits.

### 17. Multiple calls
Only the first operation executed. Append the assistant envelope once and execute every requested function in order, returning individual errors.

**Parallelize?** Only proven independent reads. Saves may affect later calls.

### 18. Call IDs
An unresolved ID broke provider follow-ups. Correlate each result with its original ID.

**Match by function name?** Two calls can use the same function with different arguments.

### 19. First message
An update of a nonexistent lead silently affected zero rows. Ensure the row exists before merging fields.

**Create only after qualification?** That loses incomplete conversations.

### 20. Upsert
A read followed by insert allowed simultaneous creators. Insert if absent, read and update under the same write transaction.

**Use REPLACE?** That can reset existing fields.

### 21. Memory
The customer name aged out of chat history. Reload structured lead data on every turn and persist the full transcript.

**Use embeddings?** Structured fields support exact retrieval more simply.

### 22. Prompt trimming
Slicing an assembled message list dropped its first entry. Limit the history query to 12 then prepend policy and profile.

**Increase the window?** That postpones the same failure.

### 23. Discounts
A generated promise could reach the customer. Use a direct refusal and the FAQ price. Model prose is not forwarded.

**Blacklist a few words?** Paraphrases can bypass that.

### 24. Hallucinations
Invented subsidies and slot claims sounded plausible. Render approved FAQ lines and verified tool results only.

**What remains uncertain?** Intent selection and extracted fields can be wrong.

### 25. Injection
Customer messages can ask the model to override policy. Treat profiles as data, validate arguments, restrict outputs and check booking consent.

**Is prompting sufficient?** No. Enforce policy at the write boundary.

### 26. Deterministic tools
Generated arithmetic and decisions vary. Compute with Decimal and explicit predicates so identical inputs produce reproducible results.

**Why use an LLM at all?** It extracts varied natural-language details and classifies questions.

### 27. Regression evidence
Four simple tests missed real failures. Record failures on unchanged code, then rerun the same assertions on fixes.

**Did every new case fail first?** No. The initial expanded suite had 23 passes.

### 28. Unit and integration
Single-function tests missed interactions. Test parsing directly and also exercise FastAPI plus temporary SQLite.

**Why both?** Unit failures localize defects, integration tests catch boundary errors.

### 29. Mocks and real inference
Mocks cannot reveal provider incompatibilities. Use mocks for exact batches and a separate live script for schema and quota behavior.

**Example?** Named selection returned 400. Required mode with one schema worked.

### 30. HTTPS
Render can route HTTPS traffic to the container port. Verify the public hostname and health endpoint after deployment.

**What survives restarts?** The database lives outside the application container. Free service cold starts and database expiry still matter.

### 31. Durable storage
Ephemeral containers can lose appointments. Reuse a named volume or durable host file.

**Can several hosts share it?** Use a transactional database service across hosts.

### 32. Docker
A container image alone does not preserve runtime data. The supplied image installs dependencies and runs two workers. Mount /data and supply secrets at runtime.

**Was Docker verified?** No. Engine errors and disk pressure prevented a container test.

### 33. Voice design
Speech adds recognition and playback latency. Proposed browser recognition posts the same normalized phone and a unique ID, then speaks the validated reply.

**Where is latency?** Endpoint detection, transcription, inference, network and speech startup. Measure each separately.

### 34. Production gaps
Public test routes expose data and a process crash can strand claims. Use synthetic data, inspect failed claims and monitor uptime. Production needs restricted reads, signatures and recovery.

**Can we promise exactly once?** No. Use outbox reconciliation and provider idempotency where available.

### 35. Scaling
SQLite serializes writes and the host is a single failure point. Keep it for this demo. Migrate to PostgreSQL for multi-host workers with unique claims and conditional row updates.

**Would Redis replace SQL?** Use Redis for caching or throttling. Keep reservations transactional.

## Live coding extensions

Start with a failing test and define the invariant before adding a route or schema.

- Rescheduling should claim the replacement and release the original atomically. Simulate a contested replacement and verify the old booking survives failure.
- Cancellation should check identity and ownership before releasing a slot. Recompute eligibility and make repeats harmless.
- Add a city to both configuration and the approved FAQ, then parameterize case and whitespace tests.
- For a qualification condition add a nullable field, schema, clarification question and boundary tests. Reuse evaluate_lead at booking.
- For another channel normalize phone and provider message IDs at the adapter. Pass turns through the same webhook service.
- For expiry distinguish temporary holds from confirmed visits. Compare aware deadlines inside the claiming transaction.
- Add a tool by declaring a schema, validating arguments, implementing a deterministic handler and testing a mixed batch.
- For PostgreSQL migrate primary keys and timestamps, backfill, compare counts and rerun worker tests before switching traffic.
- Cache immutable FAQ versions in Redis. Never authorize a booking from cached availability.
- Record latency, duplicate counts and error classes with random correlation IDs. Exclude message bodies and keys.
- Authenticate webhook signatures over raw bytes with a replay window. Restrict lead reads to staff roles.
- Apply per-sender and global rate limits before expensive model calls. Test retry semantics for throttled requests.
