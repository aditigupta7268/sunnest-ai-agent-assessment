# SunNest regression record
Starter 81ca14ec325e2400e839bcc11f130635cc012b86 on Windows Python 3.11.0rc2. FastAPI 0.115.14, Uvicorn 0.32.1, OpenAI 3.73.0, httpx 0.29.0, dotenv 1.2.4 and pytest 9.2.0.
Original four cases all showed PASS. Before production changes, python -m pytest -q --tb=no on the expanded suite yielded 33 failed, 23 passed, 4 warnings (two lifespan deprecations, Starlette/AnyIO and alias metadata). The in-process slot race and unknown tool test already passed.
Checklist: reproduce [x], delivery [ ], reservations and IST [ ], rules [ ], tool protocol and memory [ ], deployment [ ].
