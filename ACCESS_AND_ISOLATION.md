# Phase 3 authenticated report access

## Run locally

1. Install the Phase 3 dependencies with `python -m pip install -r requirements.txt`.
2. Run `python seed.py` to generate the two fixture databases.
3. If you have no local `.env`, copy `.env.example` to `.env`. Set distinct owner usernames and supply both owner passwords through the corresponding `DEMO_OWNER_*` settings. The API also accepts these settings from the process environment, which takes precedence. For HTTPS deployments, set `SESSION_COOKIE_SECURE=true`.
4. Run `python -m uvicorn app.main:create_app --factory` and open `http://127.0.0.1:8000/docs`. Call `POST /api/login` with JSON fields `username` and `password`, then call either report. Call `POST /api/logout` to end the session.

## Access and reporting

Each configured username belongs to a fixed institute. A successful login sets an opaque, HTTP-only, SameSite Strict cookie with a one-hour lifetime. The server stores the institute and expiry for that token in memory. This demo uses one API worker, and a restart clears sessions. Logout and a successful owner switch revoke the prior token on the server.

`GET /api/reports/pending-fees` and `GET /api/reports/payments-received` return itemized rows and integer-paise totals for 1–11 December 2026. The API resolves the institute from the session and selects the matching database from a server-owned map. Each report uses predefined SQL with bound date parameters. SQLite opens the file in read-only mode and enables query-only mode on the connection.

The report layer owns SQL and connections. The API owns the database path mapping. The Phase 4 planner can return a report choice and validated filters through the API without receiving any of those internals. The Phase 3 API uses no Gemini credentials.

## Results

Run `python -m unittest discover -s tests -v`. All nine tests passed, including five access tests and four seed tests.

- Anonymous calls received HTTP 401. Invalid credentials and an invalid session cookie were rejected.
- Switching owners changed pending fees from ₹3,000.00 for Maple to ₹4,300.00 for Cedar and changed the supporting rows. The previous cookie was rejected.
- A supplied institute in the login body was rejected. An institute supplied through the report query string or header had no effect on which rows were returned.
- Logout cleared the browser cookie and invalidated the old token. Requests after logout and attempts to reuse that token received HTTP 401.
- Both institute files remained byte-for-byte identical after successful reports and rejected writes. SQLite blocked writes even with its query-only setting disabled because the file was open in read-only mode.
