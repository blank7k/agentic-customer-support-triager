# Triager

A support desk for a fictional shop. Track a delivery, investigate an extra charge, and route a return to a manager. No money moves.

## Try it in one minute

Open **frontend/public/demo.html** in a browser. It works without credentials or an internet connection. The portable version uses browser rules and fictional data generated from backend/orders.py. It simulates the manager locally. It does not call an AI model or touch the database.

1. Type "Where is my package?" and then "1042". The second message supplies the order number for the first question.
2. Try "I was charged twice for 1044 and want a return". Billing and returns answer separately.
3. Try "My headphones broke. Return order 1043". Approve or decline the return. A request above $70 needs a human decision. Asking for refund status should never create a new return.

## Full application

The Next.js client (TypeScript, React) uses Supabase Auth. FastAPI (Python 3.14) accepts the access token in an HTTP header or the first WebSocket frame. PostgreSQL row-level security restricts conversation, message and ticket access. Python LangGraph routes the request to workers. A worker can pause the graph. A server-only SQL function saves the snapshot with the review. On a decision, the API reconstructs the graph from the saved snapshot, then commits the reply and review status in one database transaction.

### How a conversation works

1. FastAPI checks conversation ownership and whether a review is already pending. In store mode, LangGraph routes shipping, billing and return questions using the current message and available context.
2. The local SQLite catalog supplies ten fictional orders (1042-1051). For a follow-up like "What if it doesn't arrive tomorrow?", the agent can reuse the previous order and suggest a shipping ticket if the carrier misses its estimate.
3. For policy questions, [the retriever](backend/demo_retrieval.py) ranks passages from [the store policies](backend/demo_policies.json) by keyword relevance. No embedding service is required.
4. The application checks delivery, the ten-day return window and the $70 review threshold. An eligible $70 return is within the automatic limit. An eligible return above $70 pauses for manager review.

### Optional model and memory

Leave `SUPPORT_MODEL` empty for rules-only operation. To enable structured interpretation and response drafting, set `SUPPORT_MODEL=groq/openai/gpt-oss-20b` and `GROQ_API_KEY` in the backend environment. The provider may receive masked customer text, context and relevant sample facts or policy excerpts. Calls may incur charges. The app validates phrase selections against known facts and falls back to rules if the selected model fails. It does not switch billing providers.

With `SUPPORT_MODE=store`, the default `SUPPORT_CONTEXT=memory` loses ordinary follow-up context when the API restarts. For PostgreSQL recovery, first verify that [the context migration](backend/store_context.sql) is installed, then set `SUPPORT_CONTEXT=postgres` and restart the API. The service reads context from stored agent messages. Earlier messages are not backfilled. Pending manager reviews use separate snapshots.

## Run locally

Use the existing customer support Supabase project. The SQL files target an existing schema. Check which migrations are installed before applying changes. This repository does not bootstrap a blank Supabase project. The app reads manager authority from server-managed app_metadata.role. A profile label alone grants no access. Sign in again after an administrator grants a role. The former shared guest account is blocked from database access.

Keep backend/.env and frontend/.env.local private. Set SUPABASE_URL, SUPABASE_KEY and SUPABASE_SERVICE_ROLE_KEY on the backend. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY with the project URL and publishable key, and NEXT_PUBLIC_API_URL=http://localhost:8000 on the frontend. Never put the service role key into a public variable. Add http://localhost:3000/login to the auth redirect allowlist for confirmation emails. Use a verified personal account.

In a PowerShell terminal from the project root:

    Set-Location backend
    uv sync --locked --no-install-project
    .\.venv\Scripts\python.exe -m unittest -v
    .\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000

In another terminal:

    Set-Location frontend
    npm ci
    npm run lint
    npm run build -- --webpack
    npm start

Visit http://localhost:3000/login to sign in. The root page opens the portable demo for visitors. If dependencies are already installed, skip uv sync and npm ci. To regenerate the demo after changing fixtures, run python build_demo.py inside backend, then node demo-test.cjs from the repository root.

## Verification and deployment

[Triager CI](.github/workflows/ci.yml) runs on pull requests to main, pushes to main and manual dispatch. The backend job runs unit tests, offline response evaluation, approval replay in a fresh process and a generated-demo consistency check. The frontend job tests the portable demo, lints and builds with Webpack. On pull requests and manual runs, a third job validates both Compose files and starts the preview containers with dummy settings. It checks API liveness and the login page. These checks do not validate live OAuth, model availability or the production database.

Before exposing the application to visitors:

- Set `NEXT_PUBLIC_API_URL` to the public HTTPS API origin **before building** the frontend. Docker Compose defaults to localhost. Verify that the frontend build uses the intended Supabase URL and publishable key.
- Configure `FRONTEND_ORIGINS` with the exact frontend origin and allow the deployed login redirect in Supabase. Forward WebSocket upgrades through the HTTPS proxy.
- Verify `/health/liveness` and `/health/readiness`. Sign in with separate test accounts and confirm that customers cannot access another customer's chats.
- In a test environment, ask about 1042, restart the API and ask about a missed delivery. Request a return for 1043, restart again, and verify that a manager can decide once and the customer sees the result.

### Private EC2 preview without a domain

This preview relies on two SSH forwards from your laptop. Only someone with tunnel access can use this URL. The preview still uses the configured Supabase project, so use a test project for isolated writes. Check for existing public services on the host before starting it. This configuration does not disable older deployments.

On the server, use a separate checkout with Docker Compose v2. Set the two public Supabase variables shown below in the root `.env` and prepare `backend/.env` separately. Allow the exact login redirect `http://localhost:3000/login` in Supabase. Keep the preview ports closed to inbound traffic. Build one service at a time on small hosts.

    docker compose -f compose.preview.yml config --quiet
    docker compose -f compose.preview.yml build backend
    docker compose -f compose.preview.yml build frontend
    docker compose -f compose.preview.yml up -d --no-build
    docker compose -f compose.preview.yml ps

Stop local development servers using ports 3000 and 8000 first. On the laptop, replace the key path, SSH user and hostname below with your own values. Verify the host fingerprint and leave the tunnel running.

    ssh -i "PATH_TO_KEY.pem" -N -o ExitOnForwardFailure=yes -L 127.0.0.1:3000:127.0.0.1:13000 -L 127.0.0.1:8000:127.0.0.1:18000 USER@HOST

Check http://localhost:8000/health/readiness and open http://localhost:3000/login. The browser uses the second forward for both HTTP and WebSocket traffic. Close the tunnel with Ctrl+C. On the server, run `docker compose -f compose.preview.yml down` to remove preview containers. This does not stop EC2.

### Production containers

Use the standalone file below with a reverse proxy running on the same host. The default docker-compose.yml is for local development. Put these public settings in the ignored repository-root `.env`, replacing all examples. Keep private credentials in `backend/.env` only.

    PUBLIC_WEB_ORIGIN=https://support.example.com
    NEXT_PUBLIC_API_URL=https://api.example.com
    NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
    NEXT_PUBLIC_SUPABASE_ANON_KEY=sb_publishable_REPLACE_ME

Use the current publishable key format. Specify origins without paths or trailing slashes. Route the web origin to 127.0.0.1 port 3000 and the API origin to 127.0.0.1 port 8000, including WebSocket upgrades. Check the configuration and build before starting containers.

    docker compose -f compose.prod.yml config --quiet
    docker compose -f compose.prod.yml build

After configuring TLS and the proxy, start with `docker compose -f compose.prod.yml up -d --no-build`. Rebuild and recreate the frontend whenever public settings change.

## Scope and limitations

- Use synthetic order data only. No integration with a carrier, payment gateway or real return system.
- The public static build contains only index.html. It intentionally excludes accounts, secrets, the Python server and model calls. The full app requires a separate reachable HTTPS and WebSocket API, a configured FRONTEND_ORIGINS allowlist and a deployment-specific Supabase redirect URL.
