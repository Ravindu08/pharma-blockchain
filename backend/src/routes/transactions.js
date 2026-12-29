const express = require("express");
const { z } = require("zod");
const prisma = require("../lib/prisma");
const { authenticate, authorize } = require("../middleware/auth");
const { recordAudit } = require("../lib/audit");
const { analyzeTransactionWithAI } = require("../lib/aiClient");
const {
  isFabricEnabled,
  submitCreateTransaction,
  submitConfirmReceipt,
  queryMedicineTraceability,
} = require("../lib/fabricClient");

const router = express.Router();

const createTxSchema = z.object({
  txCode: z.string().min(3).max(60).optional(),
  regNo: z.string().min(2).max(40),
  batchNumber: z.string().min(1).max(80),
  expiryDate: z.string().min(4),
  gtin: z.string().max(64).optional().nullable(),
  quantity: z.number().int().positive(),
  unitPrice: z.number().nonnegative(),
  receiverOrgId: z.string().uuid(),
  transactionDate: z.string().optional(),
});

const confirmReceiptSchema = z.object({
  receivedQuantity: z.number().int().positive().optional(),
  discrepancyNote: z.string().max(500).optional().nullable(),
});

function buildTxCode() {
  const ts = Date.now().toString(36).toUpperCase();
  const rand = Math.random().toString(36).slice(2, 6).toUpperCase();
  return `TX-${ts}-${rand}`;
}

// GET /api/transactions/organizations (Authenticated: list valid receiver orgs)
router.get("/organizations", authenticate, async (req, res) => {
  const where = { isActive: true };
  if (req.user.role === "AGENT") {
    where.type = "DISTRIBUTOR";
  } else if (req.user.role === "DISTRIBUTOR") {
    where.type = "PHARMACY";
  }

  const organizations = await prisma.organization.findMany({
    where,
    orderBy: { name: "asc" },
    select: { id: true, name: true, type: true, address: true },
  });
  return res.json({ organizations });
});

// GET /api/transactions/traceability/:regNo (Medicine supply chain & Fabric traceability)
router.get("/traceability/:regNo", authenticate, async (req, res) => {
  const regNo = req.params.regNo.trim().toUpperCase();
  const batchNumber = String(req.query.batchNumber || "").trim().toUpperCase();

  const where = { regNo };
  if (batchNumber) {
    where.batchNumber = batchNumber;
  }

  const [offChainHistory, fabricResult] = await Promise.all([
    prisma.transaction.findMany({
      where,
      orderBy: { transactionDate: "asc" },
      include: {
        senderOrg: { select: { id: true, name: true, type: true } },
        receiverOrgIdRel: { select: { id: true, name: true, type: true } },
      },
    }),
    queryMedicineTraceability(regNo, batchNumber),
  ]);

  return res.json({
    regNo,
    batchNumber: batchNumber || null,
    fabricEnabled: isFabricEnabled(),
    onChainSubmitted: fabricResult.submitted,
    onChainRecords: fabricResult.submitted ? fabricResult.data : [],
    onChainNote: fabricResult.submitted ? "Live Hyperledger Fabric query" : fabricResult.reason,
    offChainHistory,
  });
});

// GET /api/transactions
router.get("/", authenticate, async (req, res) => {
  const status = String(req.query.status || "").trim();
  const where = {};

  if (req.user.role !== "ADMIN") {
    if (!req.user.organizationId) {
      return res.json({ transactions: [] });
    }
    where.OR = [
      { senderOrgId: req.user.organizationId },
      { receiverOrgId: req.user.organizationId },
    ];
  }

  if (status) {
    where.status = status;
  }

  const transactions = await prisma.transaction.findMany({
    where,
    orderBy: { createdAt: "desc" },
    take: 200,
    include: {
      medicine: { select: { regNo: true, brandName: true, genericName: true, manufacturer: true } },
      senderOrg: { select: { id: true, name: true, type: true } },
      receiverOrgIdRel: { select: { id: true, name: true, type: true } },
      aiAnalysis: true,
    },
  });

  return res.json({ transactions });
});

// GET /api/transactions/:id
router.get("/:id", authenticate, async (req, res) => {
  const tx = await prisma.transaction.findUnique({
    where: { id: req.params.id },
    include: {
      medicine: true,
      senderOrg: true,
      receiverOrgIdRel: true,
      createdBy: { select: { id: true, fullName: true, email: true, role: true } },
      aiAnalysis: true,
      stockMovements: { orderBy: { createdAt: "asc" } },
    },
  });

  if (!tx) {
    return res.status(404).json({ error: "Transaction not found." });
  }

  if (
    req.user.role !== "ADMIN" &&
    req.user.organizationId !== tx.senderOrgId &&
    req.user.organizationId !== tx.receiverOrgId
  ) {
    return res.status(403).json({ error: "Forbidden: you do not have access to this transaction." });
  }

  return res.json({ transaction: tx });
});

// POST /api/transactions (AGENT -> DISTRIBUTOR, or DISTRIBUTOR -> PHARMACY)
router.post("/", authenticate, authorize("AGENT", "DISTRIBUTOR"), async (req, res) => {
  const parsed = createTxSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid transaction payload.", details: parsed.error.flatten() });
  }

  if (!req.user.organizationId) {
    return res.status(400).json({ error: "Your account is not linked to an organization." });
  }

  const data = parsed.data;
  const regNo = data.regNo.trim().toUpperCase();
  const batchNumber = data.batchNumber.trim().toUpperCase();

  const [medicine, receiverOrg] = await Promise.all([
    prisma.medicine.findUnique({ where: { regNo } }),
    prisma.organization.findUnique({ where: { id: data.receiverOrgId } }),
  ]);

  if (!medicine) {
    return res.status(404).json({ error: `Medicine registration '${regNo}' not found in NMRA catalogue.` });
  }
  if (!receiverOrg || !receiverOrg.isActive) {
    return res.status(404).json({ error: "Receiver organization not found or inactive." });
  }

  if (req.user.role === "AGENT" && receiverOrg.type !== "DISTRIBUTOR") {
    return res.status(400).json({ error: "Agents can only dispatch medicines to a Distributor." });
  }
  if (req.user.role === "DISTRIBUTOR" && receiverOrg.type !== "PHARMACY") {
    return res.status(400).json({ error: "Distributors can only dispatch medicines to a Pharmacy." });
  }

  const expiryDate = new Date(data.expiryDate);
  if (Number.isNaN(expiryDate.getTime())) {
    return res.status(400).json({ error: "Invalid expiryDate." });
  }

  const txDate = data.transactionDate ? new Date(data.transactionDate) : new Date();
  if (Number.isNaN(txDate.getTime())) {
    return res.status(400).json({ error: "Invalid transactionDate." });
  }

  const totalPrice = Number((data.quantity * data.unitPrice).toFixed(2));
  const txCode = (data.txCode || buildTxCode()).trim().toUpperCase();

  // Run AI anomaly analysis (Isolation Forest + Autoencoder) before dispatch
  const aiResult = await analyzeTransactionWithAI({
    regNo,
    quantity: data.quantity,
    unitPrice: data.unitPrice,
    totalPrice,
    senderOrgId: req.user.organizationId,
    receiverOrgId: receiverOrg.id,
    expiryDate,
    txDate,
  });

  const isSuspicious = Boolean(aiResult.is_suspicious);
  const initialStatus = isSuspicious ? "PENDING_REVIEW" : "DISPATCHED";

  try {
    const created = await prisma.$transaction(async (tx) => {
      // Distributors must have sufficient batch stock before dispatching to a Pharmacy
      let senderStock = null;
      if (req.user.role === "DISTRIBUTOR") {
        senderStock = await tx.stock.findUnique({
          where: {
            organizationId_regNo_batchNumber: {
              organizationId: req.user.organizationId,
              regNo,
              batchNumber,
            },
          },
        });

        if (!senderStock || senderStock.availableQty < data.quantity) {
          const available = senderStock ? senderStock.availableQty : 0;
          throw Object.assign(
            new Error(`Insufficient batch stock for ${regNo} (${batchNumber}). Available: ${available}, Requested: ${data.quantity}.`),
            { status: 400 }
          );
        }
      }

      const newTx = await tx.transaction.create({
        data: {
          txCode,
          regNo,
          batchNumber,
          expiryDate,
          gtin: data.gtin ? data.gtin.trim() : null,
          quantity: data.quantity,
          unitPrice: data.unitPrice,
          totalPrice,
          senderOrgId: req.user.organizationId,
          receiverOrgId: receiverOrg.id,
          createdById: req.user.id,
          transactionDate: txDate,
          status: initialStatus,
          senderConfirmed: !isSuspicious,
          aiAnalysis: {
            create: {
              isolationForestScore: Number(aiResult.isolation_forest_score ?? 0),
              autoencoderError: Number(aiResult.autoencoder_error ?? 0),
              combinedScore: Number(aiResult.combined_score ?? 0),
              thresholdUsed: Number(aiResult.threshold_used ?? 0.65),
              isSuspicious,
              explanation: aiResult.explanation || null,
              featureSnapshot: aiResult.featureSnapshot || null,
            },
          },
        },
        include: {
          medicine: { select: { regNo: true, brandName: true, genericName: true } },
          senderOrg: { select: { id: true, name: true, type: true } },
          receiverOrgIdRel: { select: { id: true, name: true, type: true } },
          aiAnalysis: true,
        },
      });

      // Deduct stock immediately only when normal and dispatched; suspicious ones wait for Admin approval
      if (senderStock && !isSuspicious) {
        await tx.stock.update({
          where: { id: senderStock.id },
          data: { availableQty: { decrement: data.quantity } },
        });
        await tx.stockMovement.create({
          data: {
            stockId: senderStock.id,
            transactionId: newTx.id,
            deltaQty: -data.quantity,
            reason: "DISPATCH",
          },
        });
      }

      return newTx;
    });

    let finalTx = created;
    if (!isSuspicious) {
      const fabricRes = await submitCreateTransaction(created);
      if (fabricRes.submitted && fabricRes.data?.fabricTxId) {
        finalTx = await prisma.transaction.update({
          where: { id: created.id },
          data: { fabricTxId: fabricRes.data.fabricTxId },
          include: {
            medicine: { select: { regNo: true, brandName: true, genericName: true } },
            senderOrg: { select: { id: true, name: true, type: true } },
            receiverOrgIdRel: { select: { id: true, name: true, type: true } },
            aiAnalysis: true,
          },
        });
      }
    }

    await recordAudit({
      userId: req.user.id,
      action: isSuspicious ? "TRANSACTION_FLAGGED_FOR_REVIEW" : "TRANSACTION_DISPATCHED",
      entity: "Transaction",
      entityId: finalTx.id,
      metadata: {
        txCode: finalTx.txCode,
        regNo,
        batchNumber,
        quantity: data.quantity,
        combinedScore: aiResult.combined_score,
        isSuspicious,
        fabricTxId: finalTx.fabricTxId || null,
      },
      ipAddress: req.ip,
    });

    return res.status(201).json({ transaction: finalTx });
  } catch (err) {
    return res.status(err.status || 500).json({ error: err.message });
  }
});

// POST /api/transactions/:id/review (ADMIN human review of suspicious transaction)
router.post("/:id/review", authenticate, authorize("ADMIN"), async (req, res) => {
  const decision = String(req.body?.decision || "").trim().toUpperCase();
  const reviewNotes = req.body?.reviewNotes ? String(req.body.reviewNotes).trim() : null;

  if (!["APPROVE", "REJECT"].includes(decision)) {
    return res.status(400).json({ error: "decision must be 'APPROVE' or 'REJECT'." });
  }

  const existing = await prisma.transaction.findUnique({
    where: { id: req.params.id },
    include: { senderOrg: true, aiAnalysis: true },
  });

  if (!existing) {
    return res.status(404).json({ error: "Transaction not found." });
  }
  if (existing.status !== "PENDING_REVIEW") {
    return res.status(400).json({ error: `Cannot review transaction in status '${existing.status}'.` });
  }

  try {
    const updated = await prisma.$transaction(async (tx) => {
      let nextStatus = "REJECTED";
      if (decision === "APPROVE") {
        if (existing.senderOrg.type === "DISTRIBUTOR") {
          const senderStock = await tx.stock.findUnique({
            where: {
              organizationId_regNo_batchNumber: {
                organizationId: existing.senderOrgId,
                regNo: existing.regNo,
                batchNumber: existing.batchNumber,
              },
            },
          });
          if (!senderStock || senderStock.availableQty < existing.quantity) {
            throw Object.assign(new Error("Insufficient distributor batch stock to approve dispatch."), { status: 400 });
          }
          await tx.stock.update({
            where: { id: senderStock.id },
            data: { availableQty: { decrement: existing.quantity } },
          });
          await tx.stockMovement.create({
            data: {
              stockId: senderStock.id,
              transactionId: existing.id,
              deltaQty: -existing.quantity,
              reason: "DISPATCH",
            },
          });
        }
        nextStatus = "DISPATCHED";
      }

      const updatedTx = await tx.transaction.update({
        where: { id: existing.id },
        data: {
          status: nextStatus,
          senderConfirmed: decision === "APPROVE",
        },
        include: {
          medicine: { select: { regNo: true, brandName: true, genericName: true } },
          senderOrg: { select: { id: true, name: true, type: true } },
          receiverOrgIdRel: { select: { id: true, name: true, type: true } },
          aiAnalysis: true,
        },
      });

      if (existing.aiAnalysis) {
        await tx.aIAnalysis.update({
          where: { transactionId: existing.id },
          data: {
            reviewDecision: decision === "APPROVE" ? "APPROVED" : "REJECTED",
            reviewNotes,
            reviewedById: req.user.id,
            reviewedAt: new Date(),
          },
        });
      }

      return updatedTx;
    });

    let finalUpdated = updated;
    if (decision === "APPROVE") {
      const fabricRes = await submitCreateTransaction(updated);
      if (fabricRes.submitted && fabricRes.data?.fabricTxId) {
        finalUpdated = await prisma.transaction.update({
          where: { id: updated.id },
          data: { fabricTxId: fabricRes.data.fabricTxId },
          include: {
            medicine: { select: { regNo: true, brandName: true, genericName: true } },
            senderOrg: { select: { id: true, name: true, type: true } },
            receiverOrgIdRel: { select: { id: true, name: true, type: true } },
            aiAnalysis: true,
          },
        });
      }
    }

    await recordAudit({
      userId: req.user.id,
      action: `ADMIN_REVIEW_${decision}D`,
      entity: "Transaction",
      entityId: finalUpdated.id,
      metadata: { txCode: finalUpdated.txCode, decision, reviewNotes, fabricTxId: finalUpdated.fabricTxId || null },
      ipAddress: req.ip,
    });

    return res.json({ transaction: finalUpdated });
  } catch (err) {
    return res.status(err.status || 500).json({ error: err.message });
  }
});

// POST /api/transactions/:id/confirm-receipt (DISTRIBUTOR or PHARMACY receiver)
router.post("/:id/confirm-receipt", authenticate, authorize("DISTRIBUTOR", "PHARMACY"), async (req, res) => {
  const parsed = confirmReceiptSchema.safeParse(req.body || {});
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid receipt payload.", details: parsed.error.flatten() });
  }

  const existing = await prisma.transaction.findUnique({ where: { id: req.params.id } });
  if (!existing) {
    return res.status(404).json({ error: "Transaction not found." });
  }
  if (existing.receiverOrgId !== req.user.organizationId) {
    return res.status(403).json({ error: "Forbidden: only the designated receiver organization can confirm receipt." });
  }
  if (existing.status !== "DISPATCHED") {
    return res.status(400).json({ error: `Cannot confirm receipt from status '${existing.status}'. Expected 'DISPATCHED'.` });
  }

  const receivedQty = parsed.data.receivedQuantity ?? existing.quantity;
  if (receivedQty > existing.quantity) {
    return res.status(400).json({ error: `Received quantity (${receivedQty}) cannot exceed dispatched quantity (${existing.quantity}).` });
  }

  const discrepancyNote =
    parsed.data.discrepancyNote ||
    (receivedQty < existing.quantity ? `Shortage reported: received ${receivedQty} of ${existing.quantity}.` : null);

  const updated = await prisma.$transaction(async (tx) => {
    const updatedTx = await tx.transaction.update({
      where: { id: existing.id },
      data: {
        status: "RECEIVED",
        receiverConfirmed: true,
        receivedQuantity: receivedQty,
        discrepancyNote,
      },
      include: {
        medicine: { select: { regNo: true, brandName: true, genericName: true } },
        senderOrg: { select: { id: true, name: true, type: true } },
        receiverOrgIdRel: { select: { id: true, name: true, type: true } },
      },
    });

    const stock = await tx.stock.upsert({
      where: {
        organizationId_regNo_batchNumber: {
          organizationId: existing.receiverOrgId,
          regNo: existing.regNo,
          batchNumber: existing.batchNumber,
        },
      },
      update: {
        availableQty: { increment: receivedQty },
        expiryDate: existing.expiryDate,
      },
      create: {
        organizationId: existing.receiverOrgId,
        regNo: existing.regNo,
        batchNumber: existing.batchNumber,
        expiryDate: existing.expiryDate,
        availableQty: receivedQty,
      },
    });

    await tx.stockMovement.create({
      data: {
        stockId: stock.id,
        transactionId: existing.id,
        deltaQty: receivedQty,
        reason: "RECEIPT_CONFIRM",
      },
    });

    return updatedTx;
  });

  await recordAudit({
    userId: req.user.id,
    action: "RECEIPT_CONFIRMED",
    entity: "Transaction",
    entityId: updated.id,
    metadata: { txCode: updated.txCode, receivedQty, discrepancyNote },
    ipAddress: req.ip,
  });

  return res.json({ transaction: updated });
});

module.exports = router;
