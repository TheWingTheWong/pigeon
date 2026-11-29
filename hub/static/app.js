/* PIGEON Blackout Line Dispatch Hub — Pure DOM-API, strict-CSP client script */
"use strict";

let responderToken = sessionStorage.getItem("pigeon_responder_token") || "";

function authHeaders() {
  return responderToken ? { Authorization: "Bearer " + responderToken } : {};
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function clearNode(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

function buildBand(rawHex, urgency) {
  const band = el("div", "band");
  const hex = typeof rawHex === "string" ? rawHex : "";
  for (let i = 0; i < 23; i++) {
    const byteHex = hex.slice(i * 2, i * 2 + 2) || "00";
    let cls = "cell ";
    if (i < 10) cls += "hdr";
    else if (i < 21) cls += urgency >= 3 ? "pay crit" : "pay";
    else cls += "crc";
    const cell = el("div", cls, byteHex);
    cell.title = "byte " + String(i).padStart(2, "0");
    band.appendChild(cell);
  }
  return band;
}

function appendActiveFacts(container, obj, prefix) {
  let count = 0;
  for (const [k, v] of Object.entries(obj || {})) {
    if (v === "critical") {
      container.appendChild(el("span", "badge fact-crit", prefix + k + ": critical"));
      count++;
    } else if (v === "yes") {
      container.appendChild(el("span", "badge fact-yes", prefix + k + ": yes"));
      count++;
    }
  }
  return count;
}

function highlightPacket(hash) {
  document.querySelectorAll(".packet-card").forEach((card) => card.classList.remove("highlight"));
  const target = document.getElementById("pkt-" + hash);
  if (target) {
    target.classList.add("highlight");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

async function setStatus(hash, status) {
  const res = await fetch("/api/packets/" + encodeURIComponent(hash) + "/status", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ status }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const msgEl = document.getElementById("verify-msg");
    if (msgEl) msgEl.textContent = err.detail || "Status update failed";
    return;
  }
  await loadQueue();
}

async function loadHealth() {
  const res = await fetch("/health");
  const h = await res.json();
  const chEl = document.getElementById("pill-chdb");
  chEl.textContent = "chDB: OK (" + h.chdb.unique_packets + " uniq)";
  chEl.className = "pill ok";

  const gmEl = document.getElementById("pill-gemini");
  gmEl.textContent = h.gemini.pinned_model
    ? "Gemini: " + h.gemini.pinned_model
    : h.gemini.configured
      ? "Gemini: ready"
      : "Gemini: unconfigured";
  gmEl.className = h.gemini.configured ? "pill ok" : "pill warn";
}

function buildPacketCard(p, unlocked) {
  const card = el("div", "packet-card");
  card.id = "pkt-" + p.packet_hash;

  const top = el("div", "packet-top");
  const left = el("div");
  left.appendChild(el("span", "badge u" + p.urgency, "URGENCY " + p.urgency));
  left.appendChild(document.createTextNode(" "));
  left.appendChild(el("span", "badge", "SCORE " + p.triage_score));
  left.appendChild(document.createTextNode(" "));
  left.appendChild(el("span", "badge st-" + p.status, String(p.status || "open").toUpperCase()));
  left.appendChild(document.createTextNode(" "));
  left.appendChild(el("span", "badge", String(p.sender_lang || "unknown").toUpperCase()));
  if (p.people) {
    left.appendChild(document.createTextNode(" "));
    left.appendChild(el("span", "badge", p.people + (p.people_plus ? "+" : "") + " ppl"));
  }

  const right = el("div");
  for (const c of p.channels || []) {
    right.appendChild(el("span", "badge ch-tag", c));
    right.appendChild(document.createTextNode(" "));
  }
  right.appendChild(
    el("span", "badge", p.arrival_count + " arrival" + (p.arrival_count === 1 ? "" : "s"))
  );

  top.appendChild(left);
  top.appendChild(right);
  card.appendChild(top);
  card.appendChild(buildBand(p.raw_hex, p.urgency));

  const facts = el("div", "facts");
  let factCount = 0;
  factCount += appendActiveFacts(facts, p.medical, "");
  factCount += appendActiveFacts(facts, p.hazards, "haz:");
  factCount += appendActiveFacts(facts, p.needs, "need:");
  if (p.mobility && p.mobility !== "unknown") {
    facts.appendChild(el("span", "badge", "mobility:" + p.mobility));
    factCount++;
  }
  if (p.lift && p.lift !== "unknown") {
    facts.appendChild(el("span", "badge", "lift:" + p.lift));
    factCount++;
  }
  if (p.didnt_fit) {
    facts.appendChild(el("span", "badge fact-yes", "didnt_fit"));
    factCount++;
  }
  if (factCount === 0) {
    facts.appendChild(el("span", "muted", "No flagged conditions"));
  }
  card.appendChild(facts);

  const meta = el("div", "packet-meta");
  const locText = p.redacted
    ? "grid " + p.grid_cell + " · floor [REDACTED]"
    : "GPS " +
      (p.lat !== null && p.lon !== null ? p.lat.toFixed(5) + "," + p.lon.toFixed(5) : "unknown") +
      " · floor " +
      (p.floor !== null ? p.floor : "?") +
      " (" +
      p.building_part +
      ")";
  const metaLeft = el("div");
  metaLeft.appendChild(el("span", "", "#" + String(p.packet_hash).slice(0, 12)));
  metaLeft.appendChild(document.createTextNode(" · "));
  metaLeft.appendChild(el("span", "", locText));

  const actions = el("div", "actions");
  if (unlocked) {
    for (const st of ["open", "dispatched", "resolved"]) {
      const btn = el("button", "btn sm", st);
      btn.type = "button";
      btn.addEventListener("click", () => setStatus(p.packet_hash, st));
      actions.appendChild(btn);
    }
  } else {
    actions.appendChild(el("span", "muted", "Verify 2FA to dispatch"));
  }

  meta.appendChild(metaLeft);
  meta.appendChild(actions);
  card.appendChild(meta);
  return card;
}

async function loadQueue() {
  const res = await fetch("/api/queue", { headers: authHeaders() });
  if (res.status === 401 && responderToken) {
    responderToken = "";
    sessionStorage.removeItem("pigeon_responder_token");
    return loadQueue();
  }
  const data = await res.json();

  const unlockEl = document.getElementById("pill-unlock");
  if (data.unlocked) {
    unlockEl.textContent = "UNLOCKED (" + data.responder_id + ")";
    unlockEl.className = "pill ok";
  } else {
    unlockEl.textContent = "PII REDACTED";
    unlockEl.className = "pill locked";
  }

  document.getElementById("kpi-unique").textContent = data.stats.unique_packets;
  document.getElementById("kpi-arrivals").textContent = data.stats.total_arrivals;
  document.getElementById("kpi-dupes").textContent = data.stats.duplicates_collapsed;
  const openCnt = data.stats.by_status.open || 0;
  const doneCnt = (data.stats.by_status.dispatched || 0) + (data.stats.by_status.resolved || 0);
  document.getElementById("kpi-status").textContent = openCnt + " / " + doneCnt;

  const listEl = document.getElementById("queue-list");
  clearNode(listEl);
  if (!data.packets.length) {
    listEl.appendChild(
      el("p", "muted", "Queue is empty. Ingest a 23-byte PGN1 packet above or send an SMS via Vonage.")
    );
    return;
  }
  for (const p of data.packets) {
    listEl.appendChild(buildPacketCard(p, data.unlocked));
  }
}

function buildHashLink(hash) {
  const span = el("span", "hash-link", "#" + String(hash).slice(0, 12));
  span.addEventListener("click", () => highlightPacket(hash));
  return span;
}

function renderBrief(outEl, data) {
  clearNode(outEl);
  const b = data.brief;

  const meta = el("div", "muted");
  meta.style.marginBottom = "8px";
  meta.appendChild(document.createTextNode("Model: "));
  meta.appendChild(el("strong", "", data.model));
  meta.appendChild(
    document.createTextNode(" · Grounded on " + data.grounded_packet_count + " redacted packets")
  );
  outEl.appendChild(meta);

  outEl.appendChild(el("div", "brief-summary", b.summary));

  for (const c of b.clusters || []) {
    const card = el("div", "cluster-card");
    const title = el("div");
    title.appendChild(el("strong", "", c.label));
    card.appendChild(title);

    const action = el("div", "muted", c.action);
    action.style.margin = "4px 0";
    card.appendChild(action);

    const hashesRow = el("div");
    for (const h of c.packet_hashes || []) {
      hashesRow.appendChild(buildHashLink(h));
    }
    card.appendChild(hashesRow);
    outEl.appendChild(card);
  }

  if ((b.followups || []).length > 0) {
    const header = el("div", "muted", "didnt_fit Follow-ups (<70 chars):");
    header.style.margin = "10px 0 6px";
    outEl.appendChild(header);

    for (const f of b.followups) {
      const card = el("div", "followup-card");
      const top = el("div");
      top.appendChild(el("span", "badge", String(f.lang || "").toUpperCase()));
      top.appendChild(document.createTextNode(" "));
      top.appendChild(buildHashLink(f.packet_hash));
      top.appendChild(document.createTextNode(" (" + String(f.sms_text || "").length + "/69 chars)"));
      card.appendChild(top);

      const sms = el("div", "", f.sms_text);
      sms.style.fontFamily = "var(--mono)";
      sms.style.fontSize = "12px";
      sms.style.marginTop = "4px";
      card.appendChild(sms);
      outEl.appendChild(card);
    }
  }
}

document.getElementById("btn-ingest").addEventListener("click", async () => {
  const pgn1 = document.getElementById("ingest-pgn1").value.trim();
  const channel = document.getElementById("ingest-channel").value;
  const msgEl = document.getElementById("ingest-msg");
  const res = await fetch("/api/ingest", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ pgn1_text: pgn1, channel }),
  });
  const data = await res.json();
  if (!res.ok) {
    msgEl.textContent = "Error (" + res.status + "): " + data.detail;
    return;
  }
  const d = data.ingested;
  msgEl.textContent =
    (d.deduplicated ? "DEDUPED" : "NEW") +
    " packet #" +
    d.packet_hash.slice(0, 12) +
    " via " +
    d.channel +
    " · status=" +
    d.status +
    " · score=" +
    d.triage_score;
  await Promise.all([loadHealth(), loadQueue()]);
});

document.getElementById("btn-verify-start").addEventListener("click", async () => {
  const phone = document.getElementById("verify-phone").value.trim();
  const msgEl = document.getElementById("verify-msg");
  const res = await fetch("/api/verify/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone }),
  });
  const data = await res.json();
  if (!res.ok) {
    msgEl.textContent = "Verify error (" + res.status + "): " + data.detail;
    return;
  }
  document.getElementById("verify-req-id").value = data.request_id || "";
  msgEl.textContent = data.dev_code
    ? "Dev-local OTP issued: " + data.dev_code + " (request_id=" + data.request_id + ")"
    : "Vonage Verify v2 OTP sent (request_id=" + data.request_id + ")";
});

document.getElementById("btn-verify-check").addEventListener("click", async () => {
  const request_id = document.getElementById("verify-req-id").value.trim();
  const code = document.getElementById("verify-code").value.trim();
  const msgEl = document.getElementById("verify-msg");
  const res = await fetch("/api/verify/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request_id, code }),
  });
  const data = await res.json();
  if (!res.ok) {
    msgEl.textContent = "Check failed (" + res.status + "): " + data.detail;
    return;
  }
  responderToken = data.access_token;
  sessionStorage.setItem("pigeon_responder_token", responderToken);
  msgEl.textContent = "Verified as " + data.responder_id + ". Exact floor & GPS unlocked.";
  await loadQueue();
});

document.getElementById("btn-brief").addEventListener("click", async () => {
  const outEl = document.getElementById("brief-out");
  clearNode(outEl);
  outEl.appendChild(
    el("span", "muted", "Calling live-pinned Gemini model and checking grounding gate...")
  );
  const res = await fetch("/api/brief", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ limit: 25 }),
  });
  const data = await res.json();
  if (!res.ok) {
    clearNode(outEl);
    const errSpan = el("span", "", "Brief failed: " + (data.detail || "error"));
    errSpan.style.color = "var(--crimson)";
    outEl.appendChild(errSpan);
    return;
  }
  renderBrief(outEl, data);
  await loadHealth();
});

document
  .getElementById("btn-refresh")
  .addEventListener("click", () => Promise.all([loadHealth(), loadQueue()]));

Promise.all([loadHealth(), loadQueue()]);
