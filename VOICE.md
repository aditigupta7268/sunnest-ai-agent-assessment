# SunNest browser voice channel

[Open the Render voice page](https://sunnest-solar-agent-7nkv.onrender.com/voice) or [view the API](https://sunnest-solar-agent-7nkv.onrender.com/docs). Both channels share Render Postgres. The public page and a voice-prefixed webhook turn were checked on 21 December 2026. Actual microphone, recognition and speaker performance still require the device check below.

Open `/voice` on the same HTTPS host as `/docs`. No separate telephony account or voice credential is required. See [deployment status](DEPLOYMENT.md).

## Try it

1. Open the link in a current Chrome or Edge browser with a working microphone and speakers. Use headphones if possible. Use synthetic details only. The assessment lead endpoints are publicly readable.
2. Enter a ten-digit Indian demo number. The +91 prefix is optional. Use the same number as a prior webhook conversation to continue it. Choose English (India) or Hindi / Hinglish before starting.
3. Select **Start Call** and allow microphone access. Wait for **Listening**. Say “My name is Mira. I live in Surat. I own my roof, my bill is three thousand rupees and I plan to install in three months.” Pause at the end of the turn.
4. Check the final transcript, the Processing state, a spoken English reply and a return to Listening. Ask “What is the panel warranty?” Confirm the reply is not transcribed as a customer turn. Try mute and enable microphone, then **End Call**. No further listening should occur.
5. If blocked, allow the microphone for this site and in the operating system, reload and retry. If recognition or playback is unavailable, type into the message field and read the transcript. Starting with text does not request the microphone. In Swagger, use GET /leads/{phone} with the same number to confirm saved turns.

To run locally, follow [the project setup](README.md), run `python -m uvicorn app.main:app` and open http://localhost:8000/voice. Use HTTPS beyond localhost. For public hosting see [deployment](DEPLOYMENT.md).

## One conversation pipeline

FastAPI serves app/voice.html. Browser SpeechRecognition or webkitSpeechRecognition converts speech to text. The page shows interim text but sends only final results. Each turn posts a voice-prefixed random UUID, phone, text and UTC timestamp to POST /webhook/message. Typed fallback uses the same path. The client converts a spoken selection such as “Book S one” to S1. Only the backend can validate and reserve that ID.

Both channels normalize Indian mobile numbers to +91 plus ten digits and reuse existing unprefixed records where possible. Previously duplicated records are not automatically merged. The shared database delivery claim runs before agent.respond. Both channels share Groq configuration, the profile, prior messages, tools, eligibility, price calculations, approved FAQ, discount policy and transactional reservations. Handoff records advisor status only. No external call is placed.

The transcript shows this call. The model receives the persisted profile and recent shared history. Full user and assistant turns remain available from GET /leads/{phone}. Ending a call stops recognition and playback and ignores late responses. It cannot undo a request already received by the server.

Speech synthesis reads the validated reply. Recognition stops before processing and resumes after playback with a short delay. Muting disables input only. Stalled recognition falls back after 15 seconds. Speech services vary by browser, device, locale and network. A browser may send audio to its own speech provider. SunNest receives text and does not store recordings. Spoken number formats, mixed languages and names may require typed correction. Replies are English.

## Historical verification before the Render migration

- `python -m pytest -q` passed 88 cases including all 79 prior cases and nine new voice cases. These cover the page, shared model and profile, both directions, legacy numbers, duplicate retries, contested visits, reinitialization, invalid inputs and provider timeout.
- `node --test tests/voice_browser.test.cjs` passed three simulations with Node 22 and no additional packages. Mock speech events exercise turn IDs, duplicate callbacks, recognition suspension, playback completion, stale callbacks, denied access, timeout and mute. They do not validate hardware.
- Public HTTPS returned 200 for /voice and the existing read endpoints. A Groq text introduction created a qualified synthetic lead. The live page accepted the local number, entered Connecting, and after muting, its typed fallback returned the same name and four free slots. The browser showed Speaking then Disconnected on End Call. A subsequent text request remained qualified. The shared history contained six messages. No public appointment was consumed.
- The in-app browser did not reach confirmed microphone capture. Physical audio input, actual transcription accuracy and audible speaker output remain manual checks using the steps above.
