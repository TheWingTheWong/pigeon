# PIGEON — Security Architecture & Aikido Audit Log

PIGEON is designed around **offline-first safety, strict zero-PII boundaries, cryptographic packet integrity, and defense-in-depth** across the offline Sender, Zero-AI Receiver PWA, and 5-Partner Blackout Line Dispatch Hub.

---

## 1. Security Boundaries

### 1.1 Zero-AI Offline Receiver & Fragment-Only URL Privacy
- **Zero AI on the Receiver:** The rescuer PWA (`receiver/`, deployed live at [`https://pigeon-receiver.vercel.app`](https://pigeon-receiver.vercel.app), `193.80 KB` gzipped) contains **zero LLM code and zero network API calls**. Every rendered sentence is looked up deterministically from human-authored templates compiled before the blackout, eliminating receiver-side hallucination or medical-instruction drift.
- **URL Fragment Privacy (`/r#PGN1:...`):** When sharing a packet via the auditorium QR (`https://pigeon-receiver.vercel.app/r#PGN1:<37-char-Base32>`), the 23-byte payload sits exclusively inside the URL `#fragment`. Per RFC 3986, browsers **never transmit URL fragments in HTTP requests**, server logs, or `Referer` headers.
- **Strict Static Security Headers (`deploy/vercel.json`):**
  - `Referrer-Policy: no-referrer`
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - Strict `Content-Security-Policy` (`form-action 'none'`, `frame-ancestors 'none'`, `connect-src 'self'`)
  - `Strict-Transport-Security` with `preload`
  - `Permissions-Policy` restricting sensor access to `camera=(self)` and `microphone=(self)` only.

### 1.2 Wire Integrity (`PacketV1` — 23 Bytes Exact)
- **CRC-16/CCITT-FALSE** (`poly=0x1021`, `init=0xFFFF`, `xorout=0x0000`) over `bytes[0..20]` catches every single-character (5-bit) Crockford Base32 corruption and every ≤16-bit burst error.
- **Fail-Closed Unpacker (`hub/codec.py`):** Rejects CRC mismatches, unknown protocol versions (`version != 1`), half-sentinel GPS coordinates (`lat_q == 0xFFFFFF` XOR `lon_q == 0xFFFFFF`), reserved enum codes (`mobility ∈ {6,7}`, `building_part ∈ {6,7}`, `sender_lang == 7`), and non-zero trailing Base32 padding bits.

### 1.3 Vonage Inbound Webhook Authentication (`hub/vonage_client.py`)
- `POST /webhooks/vonage/inbound` **always** verifies:
  1. `Authorization: Bearer <jwt>` signed with `HS256` using `VONAGE_SIGNATURE_SECRET`.
  2. `payload_hash` JWT claim compared in constant time (`hmac.compare_digest`) against `sha256(raw_request_body)`.
- **Fail-Closed:** If `VONAGE_SIGNATURE_SECRET` is unset, the webhook returns `503 Service Unavailable` and never falls back to unauthenticated ingest.
- **No Raw Phone Numbers Stored:** Sender MSISDNs are hashed with SHA-256 (`source_hash`) before insertion into ClickHouse `arrivals`.

### 1.4 Responder Allowlist & Verify v2 2FA (`hub/vonage_client.py`, `hub/main.py`)
- Exact apartment floor, building part, and exact GPS coordinates remain **redacted by default** on `GET /api/queue`.
- Unlocking exact location data and transitioning dispatch statuses (`POST /api/packets/{hash}/status`) requires a short-lived signed `HS256` responder bearer token issued only after:
  1. Constant-time membership verification against `VONAGE_RESPONDER_ALLOWLIST` (non-allowlisted numbers fail with `403 Forbidden` before any OTP is requested).
  2. Single-use OTP completion via Vonage Verify v2 (`/api/verify/start` → `/api/verify/check`).
- Local development modes (`HUB_ALLOW_DEV_INGEST`, `HUB_ALLOW_DEV_VERIFY`) default to **`false`** and are additionally restricted strictly to loopback clients (`127.0.0.1` / `::1`).

### 1.5 ClickHouse (`chDB`) Injection-Proof & Dedup-Safe Storage (`hub/db.py`)
- All hashes, statuses, channels, and responder IDs are validated against strict regexes/allowlists before any SQL execution.
- All row writes use ClickHouse native `FORMAT JSONEachRow` rather than string-interpolated `VALUES(...)`.
- `packets` is immutable insert-if-absent; `packet_status` uses `ReplacingMergeTree(updated_at)` with monotonic timestamps so late duplicate arrivals from secondary channels **never** reset `dispatched` or `resolved` packets back to `open`.

### 1.6 Redacted Gemini Grounding Gate (`hub/gemini_brief.py`)
- **Zero PII Sent to Cloud LLM:** `db.get_redacted_rows_for_brief()` strips exact GPS, exact floor, building part, raw text, and phone numbers, providing only coarse ~500 m `grid_cell` and structured rescue flags.
- **Live Model Pinning:** Verified via `client.models.list()` at startup; `gemini-2.5-flash` (and any `2.5` model) is explicitly disallowed.
- **Hard Python Grounding Gate:** `validate_and_ground_brief()` verifies that **every** `packet_hash` cited anywhere in `summary`, `clusters`, or `followups` exists verbatim in the queried ClickHouse batch and that every `didnt_fit` follow-up SMS is `< 70` characters. Any unverified citation raises `GroundingViolationError` (retries once, then rejects with `502`). Gemini is strictly read-only and has no write handle to `chDB`.

### 1.7 Secret Hygiene
- Zero secrets or credentials are committed to git (`.env` and `.env.*` are gitignored; `.env.example` documents placeholders only).
- `HUB_SESSION_SECRET` defaults to a per-process CSPRNG `secrets.token_hex(32)` if unset — never a hardcoded fallback string.

---

## 2. Aikido Security Scan Log

Run scans via `./deploy/run_aikido.sh` (or Aikido GitHub App / MCP `aikido_full_scan`).

| Date (CET) | Commit / Scope | Tool | Critical | High | Medium / Low | Notes & Remediations |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `2026-11-28` | Initial `hub/`, `deploy/`, `SECURITY.md` | Pending first push / Aikido scan | — | — | — | Ready for Aikido GitHub App connection on first push and `aikido-local-scanner` pre-freeze gate (`--fail-on high`). |
