## Verification and restart recovery

From the backend directory with the project environment active, run:

```sh
python -m unittest
python evaluate_support.py
python check_review_restart.py
```

The evaluation checks status and expected facts on 11 synthetic turns. Its timing excludes startup and network calls. It is not a measure of live model accuracy. Use `python evaluate_support.py --live` for one optional configured shipping prompt. Exit code 2 means a model draft was unavailable or failed its checks. The restart check saves the fictional 1043 review to a temporary file, starts a new Python process and tests both decisions with mocked database calls.

For a fresh Supabase installation, run `backend/support_access.sql` as part of the normal database setup. Existing installations with the old approval function can apply `backend/review_manager_check.sql` once instead. Keep triager_private outside the exposed API schemas. The helper verifies confirmed, active manager accounts. Only the backend service role should invoke it. Never put the service key in the frontend.

### Optional store memory

Apply `backend/store_context.sql` once in staging before setting `SUPPORT_CONTEXT=postgres` in the backend environment and restarting. To disable it, unset the variable and restart. With the option enabled, each completed store reply stores the order number, last topic and topics awaiting an order in its own PostgreSQL message row. The next turn reads the latest agent row after checking conversation ownership. No previous messages are backfilled. Pending approvals use their existing separate snapshots. A manager decision resets lookup context. A return request missing the order number requires explicit confirmation after the customer supplies the number.

Keep one API worker and send one turn at a time per chat. This feature restores store follow-ups only. In-flight graph steps and general LangGraph checkpoints remain in memory. Verify in staging by asking where order 1042 is, restarting the API, then asking what happens if it misses tomorrow's deadline in the same chat.
