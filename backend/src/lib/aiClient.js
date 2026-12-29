const prisma = require("./prisma");

function hashMedicineType(regNo) {
  let h = 0;
  for (let i = 0; i < regNo.length; i++) {
    h = (h * 31 + regNo.charCodeAt(i)) % 20;
  }
  return h;
}

async function analyzeTransactionWithAI({
  regNo,
  quantity,
  unitPrice,
  totalPrice,
  senderOrgId,
  receiverOrgId,
  expiryDate,
  txDate,
}) {
  const [senderTxCount, receiverTxCount, lastSenderTx] = await Promise.all([
    prisma.transaction.count({ where: { senderOrgId } }),
    prisma.transaction.count({ where: { receiverOrgId } }),
    prisma.transaction.findFirst({
      where: { senderOrgId },
      orderBy: { createdAt: "desc" },
      select: { transactionDate: true },
    }),
  ]);

  const hoursSinceLastTx = lastSenderTx
    ? Math.max(0.1, (txDate.getTime() - new Date(lastSenderTx.transactionDate).getTime()) / (1000 * 60 * 60))
    : 48;
  const daysToExpiry = Math.round((expiryDate.getTime() - txDate.getTime()) / (1000 * 60 * 60 * 24));

  const features = {
    quantity: Number(quantity),
    unit_price: Number(unitPrice),
    total_price: Number(totalPrice),
    transaction_frequency: Math.max(1, senderTxCount),
    medicine_type_code: hashMedicineType(regNo),
    sender_tx_count: Math.max(1, senderTxCount),
    receiver_tx_count: Math.max(1, receiverTxCount),
    days_to_expiry: daysToExpiry,
    hours_since_last_tx: Number(hoursSinceLastTx.toFixed(2)),
  };

  const aiUrl = process.env.AI_SERVICE_URL || "http://localhost:8000";
  try {
    const resp = await fetch(`${aiUrl}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(features),
    });
    if (!resp.ok) {
      throw new Error(`AI service HTTP ${resp.status}`);
    }
    const result = await resp.json();
    return { ...result, featureSnapshot: features };
  } catch (err) {
    return {
      status: "Suspicious",
      is_suspicious: true,
      isolation_forest_score: 0,
      autoencoder_error: 0,
      combined_score: 1,
      threshold_used: 0.65,
      autoencoder_backend: "unavailable",
      explanation: `AI service unreachable (${err.message}); routed to manual Admin review.`,
      featureSnapshot: features,
    };
  }
}

module.exports = { analyzeTransactionWithAI };
