# Triager

A support desk for a fictional shop. Track a delivery, investigate an extra charge, and route a return to a manager. No money moves.

## Try it in one minute

Open **frontend/public/demo.html** in a browser. It works without credentials or an internet connection. The portable version uses browser rules and fictional data generated from backend/orders.py. It simulates the manager locally. It does not call an AI model or touch the database.

1. Type "Where is my package?" and then "1042". The second message supplies the order number for the first question.
2. Try "I was charged twice for 1044 and want a return". Billing and returns answer separately.
3. Try "My headphones broke. Return order 1043". Approve or decline the return. A request above $70 needs a human decision. Asking for refund status should never create a new return.

## Full application

The Next.js client (TypeScript, React) uses Supabase Auth. FastAPI (Python 3.14) accepts the access token in an HTTP header or the first WebSocket frame. PostgreSQL row-level security restricts conversation, message and ticket access. Python LangGraph routes the request to workers. A worker can pause the graph. A server-only SQL function saves the snapshot with the review. On a decision, the API reconstructs the graph from the saved snapshot, then commits the reply and review status in one database transaction.

By default the store uses rules for common questions and deterministic replies from three sample records. To enable AI interpretation and short empathy phrases, set SUPPORT_MODEL to a LiteLLM provider/model identifier in backend/.env (for example groq/llama-3.3-70b-versatile) and supply that provider's key. This sends masked customer text and the last topic to that provider and may incur charges. Each call uses only that model, with no cross-provider fallback. The order lookup, amounts, review rules and decisions remain under application control. On failure the rules still work. Leave it unset for the free demo. The older model-driven workflow is experimental (SUPPORT_MODE=legacy). Its retriever selects text sections by their summaries. No vector index or embedding search is used. Keep legacy mode offline for comparison tests.

## Run locally

Use the existing customer support Supabase project. Its five tables and the migration backend/support_access.sql are already installed. The migration is for that existing schema only. Do not rerun it. The app reads manager authority from server-managed app_metadata.role. A profile label alone grants no access. Sign in again after an administrator grants a role. The former shared guest account is blocked from database access.

Keep backend/.env and frontend/.env.local private. Set SUPABASE_URL, SUPABASE_KEY and SUPABASE_SERVICE_ROLE_KEY on the backend. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY with the project URL and publishable key, and NEXT_PUBLIC_API_URL=http://localhost:8000 on the frontend. Never put the service role key into a public variable. Add http://localhost:3000/login to the auth redirect allowlist for confirmation emails. Use a verified personal account.

In a PowerShell terminal from the project root:

    Set-Location backend
    uv sync --frozen
    .\.venv\Scripts\python.exe -m unittest -v
    .\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000

In another terminal:

    Set-Location frontend
    npm ci
    npm run lint
    npm run build -- --webpack
    npm start

Visit http://localhost:3000/login to sign in. The root page opens the portable demo for visitors. If dependencies are already installed, skip uv sync and npm ci. To regenerate the demo after changing fixtures, run python build_demo.py inside backend, then node demo-test.cjs from the repository root.

## Scope and limitations

- Use synthetic order data only. No integration with a carrier, payment gateway or real return system.
- Normal chat context lives in process memory. Stored messages and pending review snapshots survive restarts. Run a single API worker until ordinary checkpoints are shared.
- The public static build contains only index.html. It intentionally excludes accounts, secrets, the Python server and model calls. The full app requires a separate reachable HTTPS and WebSocket API, a configured FRONTEND_ORIGINS allowlist and a deployment-specific Supabase redirect URL.
- Before a live demo verify email sign-in, isolation across two accounts, a manager decision after an API restart and delivery of the chat reply. The offline tests use fake model and database clients.
