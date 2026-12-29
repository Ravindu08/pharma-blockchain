import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ShieldCheck,
  LogOut,
  Users,
  Package,
  AlertTriangle,
  Activity,
  Search,
  UserPlus,
  CheckCircle2,
  XCircle,
  ArrowLeftRight,
  Boxes,
  Upload,
} from "lucide-react";
import { apiFetch, apiUpload, Organization, StockRecord, TransactionRecord, User } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface AuditLogEntry {
  id: string;
  action: string;
  entity: string;
  createdAt: string;
  user?: { email: string; fullName: string; role: string } | null;
}

const STATUS_BADGE: Record<string, string> = {
  DISPATCHED: "bg-amber-100 text-amber-800",
  RECEIVED: "bg-emerald-100 text-emerald-800",
  PENDING_REVIEW: "bg-rose-100 text-rose-800",
  APPROVED: "bg-sky-100 text-sky-800",
  REJECTED: "bg-red-100 text-red-800",
};

export default function RoleDashboardPage() {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<"overview" | "transactions" | "traceability" | "ai-review" | "stock" | "import" | "reports" | "users" | "audit">("overview");
  const [traceRegNo, setTraceRegNo] = useState("M010001");
  const [traceBatch, setTraceBatch] = useState("");
  const [traceResult, setTraceResult] = useState<{
    fabricEnabled: boolean;
    onChainSubmitted: boolean;
    onChainNote?: string;
    onChainRecords: unknown[];
    offChainHistory: TransactionRecord[];
  } | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [receiverOrgs, setReceiverOrgs] = useState<Organization[]>([]);
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [stock, setStock] = useState<StockRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [totalMedicines, setTotalMedicines] = useState<number>(0);

  // Admin Create User Form
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<User["role"]>("DISTRIBUTOR");
  const [organizationId, setOrganizationId] = useState("");

  // Create Transaction Form (Agent / Distributor)
  const [regNo, setRegNo] = useState("M014753");
  const [batchNumber, setBatchNumber] = useState("BATCH-2026-01");
  const [expiryDate, setExpiryDate] = useState("2028-06-30");
  const [gtin, setGtin] = useState("");
  const [quantity, setQuantity] = useState("10");
  const [unitPrice, setUnitPrice] = useState("1200");
  const [receiverOrgId, setReceiverOrgId] = useState("");

  // NMRA Import
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadAllData() {
    if (!user) return;
    try {
      const medRes = await apiFetch<{ totalMedicines: number }>("/api/medicines/filters");
      setTotalMedicines(medRes.totalMedicines);

      const txRes = await apiFetch<{ transactions: TransactionRecord[] }>("/api/transactions");
      setTransactions(txRes.transactions);

      if (user.role === "AGENT" || user.role === "DISTRIBUTOR") {
        const recRes = await apiFetch<{ organizations: Organization[] }>("/api/transactions/organizations");
        setReceiverOrgs(recRes.organizations);
        if (recRes.organizations.length > 0 && !receiverOrgId) {
          setReceiverOrgId(recRes.organizations[0].id);
        }
      }

      if (user.role === "DISTRIBUTOR" || user.role === "PHARMACY" || user.role === "ADMIN") {
        const stRes = await apiFetch<{ stock: StockRecord[] }>("/api/stock");
        setStock(stRes.stock);
      }

      if (user.role === "ADMIN") {
        const [uRes, oRes, aRes] = await Promise.all([
          apiFetch<{ users: User[] }>("/api/users"),
          apiFetch<{ organizations: Organization[] }>("/api/users/organizations"),
          apiFetch<{ logs: AuditLogEntry[] }>("/api/audit-logs"),
        ]);
        setUsers(uRes.users);
        setOrgs(oRes.organizations);
        setAuditLogs(aRes.logs);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard data");
    }
  }

  useEffect(() => {
    loadAllData();
  }, [user]);

  async function handleCreateUser(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      await apiFetch("/api/users", {
        method: "POST",
        body: JSON.stringify({
          email,
          fullName,
          password,
          role,
          organizationId: organizationId || null,
        }),
      });
      setEmail("");
      setFullName("");
      setPassword("");
      setFeedback("User account created successfully.");
      loadAllData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create user");
    }
  }

  async function toggleUserActive(target: User) {
    setError(null);
    try {
      await apiFetch(`/api/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify({ isActive: !target.isActive }),
      });
      loadAllData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update user");
    }
  }

  async function handleCreateTransaction(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      const res = await apiFetch<{ transaction: TransactionRecord }>("/api/transactions", {
        method: "POST",
        body: JSON.stringify({
          regNo,
          batchNumber,
          expiryDate,
          gtin: gtin || null,
          quantity: Number(quantity),
          unitPrice: Number(unitPrice),
          receiverOrgId,
        }),
      });
      setFeedback(`Transaction ${res.transaction.txCode} dispatched successfully.`);
      loadAllData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create transaction");
    }
  }

  async function handleConfirmReceipt(tx: TransactionRecord) {
    setError(null);
    setFeedback(null);
    const qtyStr = window.prompt(
      `Confirm received quantity for ${tx.txCode} (Dispatched: ${tx.quantity}):`,
      String(tx.quantity)
    );
    if (qtyStr === null) return;
    const receivedQty = Number(qtyStr);
    if (!Number.isInteger(receivedQty) || receivedQty <= 0) {
      setError("Please enter a valid positive whole number for received quantity.");
      return;
    }
    const note =
      receivedQty < tx.quantity
        ? window.prompt("Quantity is less than dispatched. Enter discrepancy note:", "Shortage on delivery") || ""
        : "";

    try {
      await apiFetch(`/api/transactions/${tx.id}/confirm-receipt`, {
        method: "POST",
        body: JSON.stringify({
          receivedQuantity: receivedQty,
          discrepancyNote: note || null,
        }),
      });
      setFeedback(`Receipt confirmed for ${tx.txCode}. Stock updated.`);
      loadAllData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm receipt");
    }
  }

  async function handleAdminReview(tx: TransactionRecord, decision: "APPROVE" | "REJECT") {
    setError(null);
    setFeedback(null);
    const notes = window.prompt(`Optional review notes for ${decision} (${tx.txCode}):`, "") ?? "";
    try {
      await apiFetch(`/api/transactions/${tx.id}/review`, {
        method: "POST",
        body: JSON.stringify({ decision, reviewNotes: notes || null }),
      });
      setFeedback(`Transaction ${tx.txCode} ${decision === "APPROVE" ? "approved & dispatched" : "rejected"}.`);
      loadAllData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit review");
    }
  }

  async function handleTraceLookup(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const params = traceBatch.trim() ? `?batchNumber=${encodeURIComponent(traceBatch.trim())}` : "";
      const res = await apiFetch<{
        fabricEnabled: boolean;
        onChainSubmitted: boolean;
        onChainNote?: string;
        onChainRecords: unknown[];
        offChainHistory: TransactionRecord[];
      }>(`/api/transactions/traceability/${encodeURIComponent(traceRegNo.trim().toUpperCase())}${params}`);
      setTraceResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Traceability lookup failed");
    }
  }

  async function handleDownloadCsv(endpoint: string, filename: string) {
    setError(null);
    try {
      const token = localStorage.getItem("pharmachain_jwt");
      const res = await fetch(endpoint, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(`Download failed (${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV download failed");
    }
  }

  async function handleNmraImport(e: FormEvent) {
    e.preventDefault();
    if (!importFile) return;
    setError(null);
    setFeedback(null);
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append("file", importFile);
      const res = await apiUpload<{ totalParsed: number; newlyInserted: number; skippedDuplicates: number }>(
        "/api/medicines/import",
        fd
      );
      setFeedback(
        `NMRA Import complete: ${res.totalParsed} parsed, ${res.newlyInserted} newly inserted, ${res.skippedDuplicates} duplicates skipped.`
      );
      setImportFile(null);
      loadAllData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "NMRA import failed");
    } finally {
      setImporting(false);
    }
  }

  if (!user) return null;

  const sentCount = transactions.filter((t) => t.senderOrgId === user.organization?.id).length;
  const incomingCount = transactions.filter((t) => t.receiverOrgId === user.organization?.id).length;
  const dispatchedCount = transactions.filter((t) => t.status === "DISPATCHED").length;
  const suspiciousTxs = transactions.filter((t) => t.aiAnalysis?.isSuspicious || t.status === "PENDING_REVIEW");
  const pendingReviewCount = transactions.filter((t) => t.status === "PENDING_REVIEW").length;
  const lowStockCount = stock.filter((s) => s.availableQty <= 10).length;

  const summaryCardsByRole: Record<User["role"], { label: string; value: string; note: string }[]> = {
    AGENT: [
      { label: "Registered Medicines", value: totalMedicines.toLocaleString(), note: "NMRA Catalogue" },
      { label: "Sent Transactions", value: String(sentCount), note: "To Distributors" },
      { label: "In Transit (Dispatched)", value: String(dispatchedCount), note: "Awaiting Receipt" },
      { label: "AI Anomaly Alerts", value: String(suspiciousTxs.length), note: "Isolation Forest + AE" },
    ],
    DISTRIBUTOR: [
      { label: "Incoming Shipments", value: String(incomingCount), note: "From Agents" },
      { label: "Stock Batches", value: String(stock.length), note: "Active Inventory" },
      { label: "Outgoing to Pharmacies", value: String(sentCount), note: "Custody Transfers" },
      { label: "AI Anomaly Alerts", value: String(suspiciousTxs.length), note: "Unusual Patterns" },
    ],
    PHARMACY: [
      { label: "Incoming Deliveries", value: String(incomingCount), note: "From Distributors" },
      { label: "Available Batches", value: String(stock.length), note: "Verified Stock" },
      { label: "Low Stock Alerts", value: String(lowStockCount), note: "<= 10 units" },
      { label: "NMRA Catalogue", value: totalMedicines.toLocaleString(), note: "Verified Records" },
    ],
    ADMIN: [
      { label: "Total Users", value: String(users.length), note: "Active & Inactive" },
      { label: "Pending AI Reviews", value: String(pendingReviewCount), note: "Requires Human Decision" },
      { label: "Suspicious Alerts", value: String(suspiciousTxs.length), note: "Isolation Forest + AE" },
      { label: "Total Transactions", value: String(transactions.length), note: "Supply Chain" },
    ],
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="flex w-64 flex-col border-r border-slate-200 bg-white">
        <div className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-600 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold text-slate-900">PharmaChain AI</p>
            <p className="text-xs font-medium text-teal-700">{user.role} Portal</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3 text-sm">
          <button
            onClick={() => setActiveTab("overview")}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
              activeTab === "overview" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Activity className="h-4 w-4" />
            Dashboard Overview
          </button>

          <button
            onClick={() => setActiveTab("transactions")}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
              activeTab === "transactions" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <ArrowLeftRight className="h-4 w-4" />
            Transactions
          </button>

          <button
            onClick={() => setActiveTab("traceability")}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
              activeTab === "traceability" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <ShieldCheck className="h-4 w-4" />
            Blockchain Traceability
          </button>

          {(user.role === "DISTRIBUTOR" || user.role === "PHARMACY" || user.role === "ADMIN") && (
            <button
              onClick={() => setActiveTab("stock")}
              className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
                activeTab === "stock" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Boxes className="h-4 w-4" />
              Batch Stock
            </button>
          )}

          <Link
            to="/"
            className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium text-slate-600 hover:bg-slate-100"
          >
            <Search className="h-4 w-4" />
            Medicine Catalogue
          </Link>

          {user.role === "ADMIN" && (
            <>
              <button
                onClick={() => setActiveTab("ai-review")}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 font-medium ${
                  activeTab === "ai-review" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <AlertTriangle className="h-4 w-4" />
                  AI Review Queue
                </span>
                {pendingReviewCount > 0 && (
                  <span className="rounded-full bg-rose-600 px-2 py-0.5 text-xs text-white">
                    {pendingReviewCount}
                  </span>
                )}
              </button>
              <button
                onClick={() => setActiveTab("import")}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
                  activeTab === "import" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Upload className="h-4 w-4" />
                NMRA CSV/Excel Import
              </button>
              <button
                onClick={() => setActiveTab("reports")}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
                  activeTab === "reports" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Package className="h-4 w-4" />
                CSV Reports
              </button>
              <button
                onClick={() => setActiveTab("users")}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
                  activeTab === "users" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Users className="h-4 w-4" />
                User Management
              </button>
              <button
                onClick={() => setActiveTab("audit")}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 font-medium ${
                  activeTab === "audit" ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <AlertTriangle className="h-4 w-4" />
                Audit Logs
              </button>
            </>
          )}
        </nav>

        <div className="border-t border-slate-200 p-4">
          <p className="truncate text-sm font-semibold text-slate-900">{user.fullName}</p>
          <p className="truncate text-xs text-slate-500">{user.organization?.name || user.email}</p>
          <button
            onClick={logout}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 p-6 sm:p-8">
        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>
        )}
        {feedback && (
          <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">
            {feedback}
          </div>
        )}

        {activeTab === "overview" && (
          <div>
            <h2 className="mb-1 text-2xl font-bold text-slate-900">{user.role} Dashboard</h2>
            <p className="mb-6 text-sm text-slate-500">
              Organization: {user.organization?.name || "System Administration"}
            </p>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {summaryCardsByRole[user.role].map((card) => (
                <div key={card.label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <p className="text-xs font-medium uppercase text-slate-500">{card.label}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">{card.value}</p>
                  <p className="mt-1 text-xs text-teal-700">{card.note}</p>
                </div>
              ))}
            </div>

            <div className="mt-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-2 text-slate-900">
                <Package className="h-5 w-5 text-teal-600" />
                <h3 className="font-semibold">Phase 3 Supply Chain & Stock Active</h3>
              </div>
              <p className="mt-2 text-sm text-slate-600">
                Agent → Distributor → Pharmacy transactions, receipt confirmations with discrepancy tracking, atomic batch-level stock updates, and NMRA CSV/Excel imports are active. Phase 4 will add FastAPI AI Anomaly Detection (Isolation Forest + Autoencoder).
              </p>
            </div>
          </div>
        )}

        {activeTab === "transactions" && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">Supply Chain Transactions</h2>
              <p className="text-sm text-slate-500">Create dispatches, confirm receipts, and track medicine custody.</p>
            </div>

            {(user.role === "AGENT" || user.role === "DISTRIBUTOR") && (
              <form onSubmit={handleCreateTransaction} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="mb-4 font-semibold text-slate-900">
                  {user.role === "AGENT" ? "Dispatch Medicine to Distributor" : "Dispatch Stock to Pharmacy"}
                </h3>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
                  <input
                    type="text"
                    required
                    placeholder="NMRA Reg No (e.g. M014753)"
                    value={regNo}
                    onChange={(e) => setRegNo(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="text"
                    required
                    placeholder="Batch Number"
                    value={batchNumber}
                    onChange={(e) => setBatchNumber(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="date"
                    required
                    value={expiryDate}
                    onChange={(e) => setExpiryDate(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="text"
                    placeholder="GTIN (optional)"
                    value={gtin}
                    onChange={(e) => setGtin(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="number"
                    min={1}
                    required
                    placeholder="Quantity"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <input
                    type="number"
                    min={0}
                    step="0.01"
                    required
                    placeholder="Unit Price (LKR)"
                    value={unitPrice}
                    onChange={(e) => setUnitPrice(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <select
                    required
                    value={receiverOrgId}
                    onChange={(e) => setReceiverOrgId(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
                  >
                    <option value="">Select Receiver Organization</option>
                    {receiverOrgs.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="mt-4 flex items-center justify-between">
                  <span className="text-xs text-slate-500">
                    Total Price: LKR {(Number(quantity || 0) * Number(unitPrice || 0)).toLocaleString()}
                  </span>
                  <button
                    type="submit"
                    className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700"
                  >
                    Create & Dispatch
                  </button>
                </div>
              </form>
            )}

            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                    <tr>
                      <th className="px-4 py-3">Tx Code</th>
                      <th className="px-4 py-3">Medicine</th>
                      <th className="px-4 py-3">Batch</th>
                      <th className="px-4 py-3">Sender → Receiver</th>
                      <th className="px-4 py-3">Qty</th>
                      <th className="px-4 py-3">AI Check</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {transactions.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                          No transactions recorded yet.
                        </td>
                      </tr>
                    ) : (
                      transactions.map((tx) => {
                        const canConfirm =
                          (user.role === "DISTRIBUTOR" || user.role === "PHARMACY") &&
                          tx.receiverOrgId === user.organization?.id &&
                          tx.status === "DISPATCHED";
                        return (
                          <tr key={tx.id}>
                            <td className="px-4 py-3 font-mono text-xs font-semibold text-teal-700">{tx.txCode}</td>
                            <td className="px-4 py-3">
                              <div className="font-medium text-slate-900">{tx.medicine?.brandName || tx.regNo}</div>
                              <div className="font-mono text-xs text-slate-500">{tx.regNo}</div>
                            </td>
                            <td className="px-4 py-3 text-xs text-slate-600">
                              <div>{tx.batchNumber}</div>
                              <div className="text-slate-400">Exp: {tx.expiryDate.slice(0, 10)}</div>
                            </td>
                            <td className="px-4 py-3 text-xs text-slate-600">
                              <div>{tx.senderOrg?.name}</div>
                              <div className="text-slate-400">→ {tx.receiverOrgIdRel?.name}</div>
                            </td>
                            <td className="px-4 py-3 font-medium text-slate-900">
                              {tx.receivedQuantity ?? tx.quantity}
                              {tx.discrepancyNote && (
                                <div className="text-xs text-rose-600">{tx.discrepancyNote}</div>
                              )}
                            </td>
                            <td className="px-4 py-3 text-xs">
                              {tx.aiAnalysis ? (
                                <div>
                                  <span
                                    className={`inline-flex rounded-full px-2 py-0.5 font-semibold ${
                                      tx.aiAnalysis.isSuspicious
                                        ? "bg-rose-100 text-rose-800"
                                        : "bg-emerald-100 text-emerald-800"
                                    }`}
                                  >
                                    {tx.aiAnalysis.isSuspicious ? "Suspicious" : "Normal"} ({tx.aiAnalysis.combinedScore})
                                  </span>
                                  {tx.aiAnalysis.explanation && (
                                    <div className="mt-1 max-w-xs truncate text-slate-500" title={tx.aiAnalysis.explanation}>
                                      {tx.aiAnalysis.explanation}
                                    </div>
                                  )}
                                </div>
                              ) : (
                                <span className="text-slate-400">N/A</span>
                              )}
                            </td>
                            <td className="px-4 py-3">
                              <span
                                className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                  STATUS_BADGE[tx.status] || "bg-slate-100 text-slate-700"
                                }`}
                              >
                                {tx.status}
                              </span>
                            </td>
                            <td className="px-4 py-3">
                              {canConfirm ? (
                                <button
                                  onClick={() => handleConfirmReceipt(tx)}
                                  className="rounded bg-teal-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-teal-700"
                                >
                                  Confirm Receipt
                                </button>
                              ) : (
                                <span className="text-xs text-slate-400">—</span>
                              )}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {activeTab === "traceability" && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">Medicine & Blockchain Traceability</h2>
              <p className="text-sm text-slate-500">
                Query end-to-end custody transfers and Hyperledger Fabric on-chain records by NMRA Reg No and Batch.
              </p>
            </div>

            <form onSubmit={handleTraceLookup} className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <input
                type="text"
                required
                placeholder="NMRA Reg No (e.g. M010001)"
                value={traceRegNo}
                onChange={(e) => setTraceRegNo(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Batch Number (optional)"
                value={traceBatch}
                onChange={(e) => setTraceBatch(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700"
              >
                Trace Medicine
              </button>
            </form>

            {traceResult && (
              <div className="space-y-4">
                <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm shadow-sm">
                  <span className="font-semibold text-slate-900">Hyperledger Fabric Status: </span>
                  <span className={traceResult.onChainSubmitted ? "font-semibold text-emerald-700" : "text-amber-700"}>
                    {traceResult.onChainSubmitted
                      ? `Connected (${traceResult.onChainRecords.length} on-chain records)`
                      : traceResult.onChainNote || "Fabric test-network not connected"}
                  </span>
                </div>

                <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                  <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                    <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                      <tr>
                        <th className="px-4 py-3">Tx Code</th>
                        <th className="px-4 py-3">Batch</th>
                        <th className="px-4 py-3">Custody Flow</th>
                        <th className="px-4 py-3">Qty</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Fabric Tx ID</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {traceResult.offChainHistory.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                            No custody records found for this query.
                          </td>
                        </tr>
                      ) : (
                        traceResult.offChainHistory.map((tx) => (
                          <tr key={tx.id}>
                            <td className="px-4 py-3 font-mono text-xs font-semibold text-teal-700">{tx.txCode}</td>
                            <td className="px-4 py-3 text-xs text-slate-600">{tx.batchNumber}</td>
                            <td className="px-4 py-3 text-xs text-slate-700">
                              {tx.senderOrg?.name} → {tx.receiverOrgIdRel?.name}
                            </td>
                            <td className="px-4 py-3 font-medium">{tx.receivedQuantity ?? tx.quantity}</td>
                            <td className="px-4 py-3">
                              <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${STATUS_BADGE[tx.status] || "bg-slate-100"}`}>
                                {tx.status}
                              </span>
                            </td>
                            <td className="px-4 py-3 font-mono text-xs text-slate-500">
                              {tx.fabricTxId || "Off-chain (Fabric disabled)"}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === "ai-review" && user.role === "ADMIN" && (
          <div className="space-y-4">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">AI Anomaly Alerts & Human Review</h2>
              <p className="text-sm text-slate-500">
                Transactions flagged for unusual behavior by Isolation Forest + Autoencoder require Admin approval before dispatch or blockchain recording.
              </p>
            </div>
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Tx Code</th>
                    <th className="px-4 py-3">Medicine / Qty</th>
                    <th className="px-4 py-3">Scores (Combined / IF / AE)</th>
                    <th className="px-4 py-3">Explanation</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Review Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {suspiciousTxs.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                        No suspicious transactions flagged.
                      </td>
                    </tr>
                  ) : (
                    suspiciousTxs.map((tx) => (
                      <tr key={tx.id}>
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-teal-700">{tx.txCode}</td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-900">{tx.medicine?.brandName || tx.regNo}</div>
                          <div className="text-xs text-slate-500">Qty: {tx.quantity} | Total: LKR {String(tx.totalPrice)}</div>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-700">
                          {tx.aiAnalysis
                            ? `${tx.aiAnalysis.combinedScore} | IF: ${tx.aiAnalysis.isolationForestScore} | AE: ${tx.aiAnalysis.autoencoderError}`
                            : "—"}
                        </td>
                        <td className="max-w-xs px-4 py-3 text-xs text-slate-600">
                          {tx.aiAnalysis?.explanation || "—"}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${STATUS_BADGE[tx.status] || "bg-slate-100"}`}>
                            {tx.status}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          {tx.status === "PENDING_REVIEW" ? (
                            <div className="flex gap-2">
                              <button
                                onClick={() => handleAdminReview(tx, "APPROVE")}
                                className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                              >
                                Approve
                              </button>
                              <button
                                onClick={() => handleAdminReview(tx, "REJECT")}
                                className="rounded bg-rose-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-rose-700"
                              >
                                Reject
                              </button>
                            </div>
                          ) : (
                            <span className="text-xs text-slate-500">{tx.aiAnalysis?.reviewDecision || "Reviewed"}</span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "stock" && (
          <div className="space-y-4">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">Batch-Level Medicine Stock</h2>
              <p className="text-sm text-slate-500">Stock updates automatically upon receipt confirmation and dispatch.</p>
            </div>
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Reg No</th>
                    <th className="px-4 py-3">Medicine</th>
                    <th className="px-4 py-3">Batch</th>
                    <th className="px-4 py-3">Expiry</th>
                    <th className="px-4 py-3">Available Qty</th>
                    {user.role === "ADMIN" && <th className="px-4 py-3">Organization</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {stock.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                        No stock batches available yet. Confirm an incoming delivery to add stock.
                      </td>
                    </tr>
                  ) : (
                    stock.map((s) => (
                      <tr key={s.id}>
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-teal-700">{s.regNo}</td>
                        <td className="px-4 py-3 font-medium text-slate-900">{s.medicine?.brandName}</td>
                        <td className="px-4 py-3 text-slate-600">{s.batchNumber}</td>
                        <td className="px-4 py-3 text-slate-600">{s.expiryDate.slice(0, 10)}</td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                              s.availableQty <= 10
                                ? "bg-rose-100 text-rose-800"
                                : "bg-emerald-100 text-emerald-800"
                            }`}
                          >
                            {s.availableQty}
                          </span>
                        </td>
                        {user.role === "ADMIN" && (
                          <td className="px-4 py-3 text-xs text-slate-600">{s.organization?.name}</td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "reports" && user.role === "ADMIN" && (
          <div className="max-w-xl space-y-4">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">Export Research & Audit Reports</h2>
              <p className="text-sm text-slate-500">Download CSV reports for transactions, AI anomaly scores, and batch stock.</p>
            </div>
            <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <button
                onClick={() => handleDownloadCsv("/api/reports/transactions.csv", "pharmachain_transactions.csv")}
                className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700"
              >
                Download Transactions & AI CSV
              </button>
              <button
                onClick={() => handleDownloadCsv("/api/reports/stock.csv", "pharmachain_stock.csv")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
              >
                Download Batch Stock CSV
              </button>
            </div>
          </div>
        )}

        {activeTab === "import" && user.role === "ADMIN" && (
          <div className="max-w-xl space-y-4">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">Import NMRA Medicine Registry</h2>
              <p className="text-sm text-slate-500">
                Upload an official NMRA CSV, XLS, or XLSX export to add or update registered medicines.
              </p>
            </div>
            <form onSubmit={handleNmraImport} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <input
                type="file"
                accept=".csv,.xls,.xlsx"
                required
                onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-teal-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-teal-700 hover:file:bg-teal-100"
              />
              <button
                type="submit"
                disabled={importing || !importFile}
                className="mt-4 rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700 disabled:opacity-50"
              >
                {importing ? "Importing..." : "Upload & Import NMRA Data"}
              </button>
            </form>
          </div>
        )}

        {activeTab === "users" && user.role === "ADMIN" && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">User Management</h2>
              <p className="text-sm text-slate-500">Create, assign roles, and activate/deactivate system users.</p>
            </div>

            <form onSubmit={handleCreateUser} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-4 flex items-center gap-2 font-semibold text-slate-900">
                <UserPlus className="h-4 w-4 text-teal-600" />
                Create New User
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
                <input
                  type="text"
                  required
                  placeholder="Full Name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="email"
                  required
                  placeholder="Email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="password"
                  required
                  minLength={6}
                  placeholder="Password (min 6)"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as User["role"])}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="AGENT">AGENT</option>
                  <option value="DISTRIBUTOR">DISTRIBUTOR</option>
                  <option value="PHARMACY">PHARMACY</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
                <select
                  value={organizationId}
                  onChange={(e) => setOrganizationId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Select Organization</option>
                  {orgs.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.name}
                    </option>
                  ))}
                </select>
              </div>
              <button
                type="submit"
                className="mt-4 rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700"
              >
                Create User
              </button>
            </form>

            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Email</th>
                    <th className="px-4 py-3">Role</th>
                    <th className="px-4 py-3">Organization</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-3 font-medium text-slate-900">{u.fullName}</td>
                      <td className="px-4 py-3 text-slate-600">{u.email}</td>
                      <td className="px-4 py-3">
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                          {u.role}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{u.organization?.name || "—"}</td>
                      <td className="px-4 py-3">
                        {u.isActive ? (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-red-700">
                            <XCircle className="h-3.5 w-3.5" /> Inactive
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <button
                          onClick={() => toggleUserActive(u)}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-100"
                        >
                          {u.isActive ? "Deactivate" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "audit" && user.role === "ADMIN" && (
          <div>
            <h2 className="mb-4 text-2xl font-bold text-slate-900">Security Audit Logs</h2>
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Timestamp</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Entity</th>
                    <th className="px-4 py-3">Actor</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="px-4 py-3 text-xs text-slate-500">
                        {new Date(log.createdAt).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-teal-700">{log.action}</td>
                      <td className="px-4 py-3 text-slate-600">{log.entity}</td>
                      <td className="px-4 py-3 text-slate-600">{log.user?.email || "Anonymous"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
