# Project memory — Instagram DM auto-reply bot

FastAPI app that answers Instagram DMs/comments for @el_john_john04.
`app.py` (webhook + OAuth callback), `brain.py` (reply, falls back to `FALLBACK_REPLY`), `setup.py`
(validate token + subscribe), tests in `tests/`.

Hard-won facts:
- New Meta apps use **Unified Login**; the resulting SUAT token only works on `graph.facebook.com`.
- OAuth code exchange goes to `graph.facebook.com/v27.0/oauth/access_token`.
- Webhook needs both `POST /{APP_ID}/subscriptions` and `POST /{IG_ID}/subscribed_apps`, and the
  latter rejects form-data params — use the query string.
- `entry.id` in the webhook payload is the IG account id; no need to configure it.
- The public URL `https://work-1-<id>.prod-runtime.all-hands.dev` proxies port 12000 (temporary).

Details and IDs: see `2026-12-15.md`.
