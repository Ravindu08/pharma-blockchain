const test = require("node:test");
const assert = require("node:assert/strict");

const BASE_URL = process.env.TEST_BASE_URL || "http://localhost:4000";

async function postJson(path, body, token) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  return { status: res.status, data: await res.json().catch(() => ({})) };
}

test("Public health & NMRA medicine catalogue work without auth", async () => {
  const h = await fetch(`${BASE_URL}/api/health`);
  assert.equal(h.status, 200);
  const hData = await h.json();
  assert.equal(hData.status, "ok");

  const m = await fetch(`${BASE_URL}/api/medicines?q=PARACETAMOL&limit=5`);
  assert.equal(m.status, 200);
  const mData = await m.json();
  assert.ok(mData.pagination.total > 0);
});

test("RBAC blocks unauthenticated and unauthorized role requests", async () => {
  const unauth = await fetch(`${BASE_URL}/api/users`);
  assert.equal(unauth.status, 401);

  const agentLogin = await postJson("/api/auth/login", {
    email: "agent@pharmachain.local",
    password: "DemoUser@2026",
  });
  assert.equal(agentLogin.status, 200);

  const forbidden = await fetch(`${BASE_URL}/api/users`, {
    headers: { Authorization: `Bearer ${agentLogin.data.token}` },
  });
  assert.equal(forbidden.status, 403);
});

test("Admin CSV report endpoint exports valid CSV", async () => {
  const adminLogin = await postJson("/api/auth/login", {
    email: "admin@pharmachain.local",
    password: "DemoUser@2026",
  });
  assert.equal(adminLogin.status, 200);

  const csvRes = await fetch(`${BASE_URL}/api/reports/transactions.csv`, {
    headers: { Authorization: `Bearer ${adminLogin.data.token}` },
  });
  assert.equal(csvRes.status, 200);
  const csvText = await csvRes.text();
  assert.ok(csvText.startsWith("TxCode,RegNo,BrandName"));
});
