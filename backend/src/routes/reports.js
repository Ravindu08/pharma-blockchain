const express = require("express");
const prisma = require("../lib/prisma");
const { authenticate, authorize } = require("../middleware/auth");

const router = express.Router();

function csvEscape(val) {
  if (val === null || val === undefined) return "";
  const str = String(val);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function toCsv(headers, rows) {
  const lines = [headers.map(csvEscape).join(",")];
  for (const row of rows) {
    lines.push(row.map(csvEscape).join(","));
  }
  return lines.join("\n");
}

router.use(authenticate, authorize("ADMIN"));

// GET /api/reports/transactions.csv
router.get("/transactions.csv", async (_req, res) => {
  const txs = await prisma.transaction.findMany({
    orderBy: { createdAt: "desc" },
    include: {
      medicine: { select: { brandName: true } },
      senderOrg: { select: { name: true } },
      receiverOrgIdRel: { select: { name: true } },
      aiAnalysis: true,
    },
  });

  const headers = [
    "TxCode",
    "RegNo",
    "BrandName",
    "BatchNumber",
    "Quantity",
    "TotalPrice",
    "Sender",
    "Receiver",
    "Status",
    "AISuspicious",
    "AIScore",
    "ReviewDecision",
    "FabricTxId",
    "TransactionDate",
  ];
  const rows = txs.map((t) => [
    t.txCode,
    t.regNo,
    t.medicine?.brandName || "",
    t.batchNumber,
    t.quantity,
    t.totalPrice,
    t.senderOrg?.name || "",
    t.receiverOrgIdRel?.name || "",
    t.status,
    t.aiAnalysis ? t.aiAnalysis.isSuspicious : "",
    t.aiAnalysis ? t.aiAnalysis.combinedScore : "",
    t.aiAnalysis?.reviewDecision || "",
    t.fabricTxId || "",
    t.transactionDate.toISOString(),
  ]);

  res.setHeader("Content-Type", "text/csv; charset=utf-8");
  res.setHeader("Content-Disposition", 'attachment; filename="pharmachain_transactions.csv"');
  return res.send(toCsv(headers, rows));
});

// GET /api/reports/stock.csv
router.get("/stock.csv", async (_req, res) => {
  const stock = await prisma.stock.findMany({
    orderBy: { availableQty: "asc" },
    include: {
      medicine: { select: { brandName: true } },
      organization: { select: { name: true, type: true } },
    },
  });

  const headers = ["Organization", "OrgType", "RegNo", "BrandName", "BatchNumber", "ExpiryDate", "AvailableQty"];
  const rows = stock.map((s) => [
    s.organization?.name || "",
    s.organization?.type || "",
    s.regNo,
    s.medicine?.brandName || "",
    s.batchNumber,
    s.expiryDate.toISOString().slice(0, 10),
    s.availableQty,
  ]);

  res.setHeader("Content-Type", "text/csv; charset=utf-8");
  res.setHeader("Content-Disposition", 'attachment; filename="pharmachain_stock.csv"');
  return res.send(toCsv(headers, rows));
});

module.exports = router;
