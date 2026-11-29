# PIGEON — Security Architecture & Aikido Audit Log

PIGEON is designed around **offline-first safety, strict zero-PII boundaries, cryptographic packet integrity, and defense-in-depth** across the offline Sender, Zero-AI Receiver PWA, and 5-Partner Blackout Line Dispatch Hub.

---

## 1. Security Boundaries

### 1.1 Zero-AI Offline Receiver & Fragment-Only URL Privacy
- **Zero AI on the Receiver:** The rescuer PWA (`receiver/`, deployed live at [`https://pigeon-receiver.vercel.app`](https://pigeon-receiver.vercel.app), `193.80 KB` gzipped) contains **zero LLM code and zero network API calls**. Every rendered sentence is looked up deterministically from human-authored templates compiled before the blackout, eliminating receiver-side hallucination or medical-instruction drift.
- **URL Fragment Privacy (`/r#PGN1:...`):** When sharing a packet via the auditorium QR (`https://pigeon-receiver.vercel.app/r#PGN1:<37-char-Base32>`), the 23-byte payload sits exclusively inside the URL `#fragment`. Per RFC 3986, browsers **never transmit URL fragments in HTTP requests**, server logs, or `Referer` headers.
- **Strict Static Security Headers (`deploy/vercel.json`, live-verified on `/` and `/r`):**
  - `Referrer-Policy: no-referrer`
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - Strict `Content-Security-Policy` (`default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; form-action 'none'; frame-ancestors 'none'; connect-src 'self'`)
  - `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`
  - `Permissions-Policy: camera=(self), microphone=(self), geolocation=(), payment=(), usb=()`
  - `/sw.js` served with `Cache-Control: no-cache, no-store, must-revalidate` and `Service-Worker-Allowed: /`.

### 1.2 Wire Integrity (`PacketV1` — 23 Bytes Exact)
- **CRC-16/CCITT-FALSE** (`poly=0x1021`, `init=0xFFFF`, `xorout=0x0000`) over `bytes[0..20]` catches every single-character (5-bit) Crockford Base32 corruption and every ≤16-bit burst error (`37/37` single-char tamper tests verified).
- **Fail-Closed Unpacker (`hub/codec.py`):** Rejects CRC mismatches, unknown protocol versions (`version != 1`), half-sentinel GPS coordinates (`lat_q == 0xFFFFFF` XOR `lon_q == 0xFFFFFF`), reserved enum codes (`mobility ∈ {6,7}`, `building_part ∈ {6,7}`, `sender_lang == 7`), and non-zero trailing Base32 padding bits. Verified bit-for-bit against `200/200` TS-generated golden vectors.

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
- All hashes, statuses, channels, database names, and responder IDs are validated against strict regexes/allowlists before any SQL execution.
- Lookups use ClickHouse native parameterized queries (`{packet_hash:String}`), and all row writes use ClickHouse native `FORMAT JSONEachRow` rather than string-interpolated `VALUES(...)`.
- `packets` is immutable insert-if-absent; `packet_status` uses `ReplacingMergeTree(updated_at)` with monotonic timestamps so late duplicate arrivals from secondary channels **never** reset `dispatched` or `resolved` packets back to `open`.

### 1.6 Redacted Gemini Grounding Gate (`hub/gemini_brief.py`)
- **Zero PII Sent to Cloud LLM:** `db.get_redacted_rows_for_brief()` strips exact GPS, exact floor, building part, raw text, and phone numbers, providing only coarse ~500 m `grid_cell` and structured rescue flags.
- **Live Model Pinning:** Verified via `client.models.list()` at startup (`gemini-3.8-flash`); `gemini-2.5-flash` (and any `2.5` model) is explicitly disallowed.
- **Hard Python Grounding Gate:** `validate_and_ground_brief()` verifies that **every** `packet_hash` cited anywhere in `summary`, `clusters`, or `followups` exists verbatim in the queried ClickHouse batch and that every `didnt_fit` follow-up SMS is `< 70` characters. Any unverified citation raises `GroundingViolationError` (retries once, then rejects with `502`). Gemini is strictly read-only and has no write handle to `chDB`.

### 1.7 Hub Dashboard Strict-CSP & Zero-DOM-XSS (`hub/static/index.html`, `hub/static/app.js`, `hub/main.py`)
- All client JavaScript lives in `/static/app.js` with **zero `innerHTML`**, **zero `dangerouslySetInnerHTML`**, and **zero inline `onclick=` handlers** (100% `document.createElement` + `textContent` + `addEventListener`).
- Enforces `Content-Security-Policy: default-src 'self'; script-src 'self'; ...` (no `'unsafe-inline'` in `script-src`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `Permissions-Policy: camera=(), microphone=(), geolocation=()`.
- Upstream 502/503 exceptions are logged server-side and return generic client-safe messages without exposing internal URLs or stack traces.

### 1.8 Secret Hygiene
- Zero secrets or credentials are committed anywhere in git history (`.env` and `.env.*` are gitignored; `.env.example` documents placeholders only).
- `HUB_SESSION_SECRET` defaults to a per-process CSPRNG `secrets.token_hex(32)` if unset — never a hardcoded fallback string.

---

## 2. Overnight Security, Dependency & Live-Header Audit (`2026-11-29`)

### 2.1 Checks Executed

| Check | Scope | Result | Details |
| :--- | :--- | :---: | :--- |
| **Full Git History Secret Scan** | `git log --all -p` + `git ls-files` across all commits | **PASS (`0` leaks)** | Zero API keys (`AIza`, `sk-`, `ghp_`, `github_pat_`, `hf_`, `AKIA`), private keys, or populated `.env` secrets anywhere in git history. Only `.env.example` tracked. |
| **Python SAST Audit** | `hub/`, `eval/`, `distil/` | **PASS (`0` Critical/High)** | Zero `shell=True`, `os.system`, `yaml.load`, `pickle.load`, `eval`/`exec`, weak `md5`/`sha1`, `verify=False`, or open CORS. Every `httpx.Client` / `urlopen` call sets an explicit `timeout`. All `chDB` SQL uses native params + `JSONEachRow` + strict regex/allowlists. |
| **TypeScript / HTML SAST Audit** | `hub/static/`, `sender/`, `receiver/`, `codec/`, `render/` | **1 Real Finding → REMEDIATED** | Found `innerHTML` + inline `onclick=` + `script-src 'unsafe-inline'` in `hub/static/index.html` (see §2.2). Zero `dangerouslySetInnerHTML`, `innerHTML`, `eval`, or `new Function` in `sender/`, `receiver/`, `codec/`, `render/`. |
| **Python Dependency CVE Audit (OSV.dev)** | All `52` installed packages in `hub/.venv` (`hub/requirements.txt` + transitives) | **PASS (`0` CVEs)** | Live `api.osv.dev/v1/querybatch` check returned **`0` advisories** across all 52 packages. |
| **JS/TS Production Dependency Audit** | `npm audit --omit=dev` in `codec/ts`, `render`, `sender`, `receiver` | **PASS (`0` vulns)** | `0 vulnerabilities` across all 4 production dependency trees. |
| **JS/TS Full Dependency Audit (incl. `devDependencies`)** | `npm audit` in `codec/ts`, `render`, `sender`, `receiver` | **1 Real Finding → REMEDIATED (`0` vulns)** | `sender/` and `receiver/`: `0` vulnerabilities. `codec/ts/` and `render/` initially flagged `vitest <=4.1.10` (`tinypool <=2.1.1` Critical & `@vitest/mocker <=4.1.11` Moderate). Upgraded both to `vitest ^5.1.2` (`2a8c08f`); verified **`found 0 vulnerabilities`** across all 4 full lockfiles and `16/16` + `9/9` tests passing. |
| **Live Production Header Audit** | `curl -sI https://pigeon-receiver.vercel.app/` (`/`, `/r`, `/sw.js`) | **PASS** | HTTP/2 `200`, strict CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, HSTS `preload`, `Permissions-Policy`, and `/sw.js` `no-cache, no-store, must-revalidate` verified live. |
| **Hub Cryptographic & Grounding Tests** | `hub/tests/` (`16` unit/integration + `e2e_live_smoke.py`) | **PASS (`17/17`)** | Verified HS256+SHA-256 webhook fail-closed (missing/wrong secret/tampered body), Verify v2 allowlist & single-use OTP, chDB dedup + status preservation, strict CSP/zero-`innerHTML`, and live `gemini-3.8-flash` grounding gate. |

### 2.2 Real Findings & Remediations Logged

1. **[REMEDIATED — `hub/static/index.html`, `hub/static/app.js`, `hub/main.py`] Eliminated `innerHTML`, Inline Event Handlers & `script-src 'unsafe-inline'`:**
   - **Finding:** Initial Hub dashboard used `innerHTML` with template literals and inline `onclick="..."` attributes, requiring `'unsafe-inline'` in `Content-Security-Policy: script-src`.
   - **Fix:** Moved all client JS into `hub/static/app.js`, rewrote every dynamic render with pure DOM APIs (`document.createElement`, `textContent`, `addEventListener`), tightened Hub CSP to `script-src 'self'` + `Permissions-Policy: camera=(), microphone=(), geolocation=()`, and added automated regression assertions in `hub/tests/test_vonage_and_api.py`.
2. **[REMEDIATED — `hub/main.py`] Sanitized Upstream 502/503 Error Responses:**
   - **Finding:** Raw upstream exception strings (`str(exc)`) from Vonage/Gemini errors were forwarded directly in HTTP 502/503 `detail` bodies.
   - **Fix:** Logged full diagnostics server-side via `logger.warning(...)` and returned clean, non-leaky client error messages.
3. **[REMEDIATED (`2a8c08f`) — `codec/ts/package.json`, `render/package.json`] Upgraded `vitest` DevDependency (`tinypool` Critical Advisory):**
   - **Finding:** Production builds (`--omit=dev`) had `0` vulnerabilities, but `codec/ts` and `render` devDependencies pinned `vitest <=4.1.10` (transitive `tinypool <=2.1.1` Critical, `@vitest/mocker <=4.1.11` Moderate).
   - **Fix:** Upgraded `vitest` to `^5.1.2` in both `codec/ts` and `render`; verified `npm audit` returns `found 0 vulnerabilities` across all 4 JS/TS lockfiles (`codec/ts`, `render`, `sender`, `receiver`) and re-verified `16/16` codec tests + `9/9` render tests passing.

---

## 3. Aikido Security Scan Log

Run scans via `./deploy/run_aikido.sh` (or Aikido GitHub App / MCP `aikido_full_scan`).

| Date (CET) | Commit / Scope | Tool | Critical | High | Medium / Low | Notes & Remediations |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `2026-11-29` | Full repo (`2a8c08f` — `hub/`, `deploy/`, `sender/`, `receiver/`, `codec/`, `render/`, `eval/`, `distil/`) | Overnight SAST + Git History + OSV.dev + full `npm audit` + Live Vercel Headers | `0` (`2` devDep CVEs found & remediated) | `0` | `0` (`1` Hub DOM/CSP + `1` devDep Moderate found & remediated) | Removed `innerHTML` & `script-src 'unsafe-inline'` in `hub/`; sanitized 502/503 details; upgraded `vitest` to `^5.1.2` in `codec/ts` & `render`; verified `0` secrets in git history, `0` OSV CVEs across 52 Python pkgs, `0` full-lockfile npm vulns across all 4 JS/TS packages, live Vercel security headers verified. |
