"use strict";

const { Contract } = require("fabric-contract-api");

class PharmaChainContract extends Contract {
  constructor() {
    super("PharmaChainContract");
  }

  _requireNonEmpty(value, fieldName) {
    if (!value || String(value).trim() === "") {
      throw new Error(`Missing required field: ${fieldName}`);
    }
    return String(value).trim();
  }

  /**
   * CreateTransaction records a custody transfer on the Hyperledger Fabric ledger.
   * Note: Detailed AI scores and PII remain off-chain in PostgreSQL.
   */
  async CreateTransaction(
    ctx,
    txId,
    regNo,
    batchNumber,
    quantity,
    senderOrg,
    receiverOrg,
    timestamp,
    approvalStatus
  ) {
    const id = this._requireNonEmpty(txId, "txId");
    const exists = await ctx.stub.getState(id);
    if (exists && exists.length > 0) {
      throw new Error(`Transaction ${id} already exists on the ledger.`);
    }

    const qty = Number(quantity);
    if (!Number.isFinite(qty) || qty <= 0) {
      throw new Error("quantity must be a positive number.");
    }

    const status = this._requireNonEmpty(approvalStatus, "approvalStatus").toUpperCase();
    if (!["APPROVED", "PENDING_REVIEW"].includes(status)) {
      throw new Error("Initial ledger approvalStatus must be APPROVED or PENDING_REVIEW.");
    }

    const record = {
      docType: "transaction",
      txId: id,
      regNo: this._requireNonEmpty(regNo, "regNo").toUpperCase(),
      batchNumber: this._requireNonEmpty(batchNumber, "batchNumber").toUpperCase(),
      quantity: qty,
      senderOrg: this._requireNonEmpty(senderOrg, "senderOrg"),
      receiverOrg: this._requireNonEmpty(receiverOrg, "receiverOrg"),
      timestamp: this._requireNonEmpty(timestamp, "timestamp"),
      approvalStatus: status,
      receiptConfirmed: false,
      receivedQuantity: null,
      submittedByMsp: ctx.clientIdentity.getMSPID(),
      reviewHistory: [],
    };

    await ctx.stub.putState(id, Buffer.from(JSON.stringify(record)));
    ctx.stub.setEvent("TransactionCreated", Buffer.from(JSON.stringify({ txId: id, regNo: record.regNo, status })));
    return JSON.stringify(record);
  }

  async ApproveTransaction(ctx, txId, reviewerId, timestamp) {
    const id = this._requireNonEmpty(txId, "txId");
    const raw = await ctx.stub.getState(id);
    if (!raw || raw.length === 0) {
      throw new Error(`Transaction ${id} not found.`);
    }

    const record = JSON.parse(raw.toString());
    if (record.approvalStatus === "REJECTED") {
      throw new Error(`Transaction ${id} was already rejected and cannot be approved.`);
    }

    record.approvalStatus = "APPROVED";
    record.reviewHistory.push({
      decision: "APPROVED",
      reviewerId: this._requireNonEmpty(reviewerId, "reviewerId"),
      mspId: ctx.clientIdentity.getMSPID(),
      timestamp: this._requireNonEmpty(timestamp, "timestamp"),
    });

    await ctx.stub.putState(id, Buffer.from(JSON.stringify(record)));
    ctx.stub.setEvent("TransactionApproved", Buffer.from(JSON.stringify({ txId: id })));
    return JSON.stringify(record);
  }

  async RejectTransaction(ctx, txId, reviewerId, reason, timestamp) {
    const id = this._requireNonEmpty(txId, "txId");
    const raw = await ctx.stub.getState(id);
    if (!raw || raw.length === 0) {
      throw new Error(`Transaction ${id} not found.`);
    }

    const record = JSON.parse(raw.toString());
    if (record.receiptConfirmed) {
      throw new Error(`Transaction ${id} already confirmed receipt and cannot be rejected.`);
    }

    record.approvalStatus = "REJECTED";
    record.reviewHistory.push({
      decision: "REJECTED",
      reviewerId: this._requireNonEmpty(reviewerId, "reviewerId"),
      reason: reason ? String(reason).trim() : "Rejected by Admin review",
      mspId: ctx.clientIdentity.getMSPID(),
      timestamp: this._requireNonEmpty(timestamp, "timestamp"),
    });

    await ctx.stub.putState(id, Buffer.from(JSON.stringify(record)));
    ctx.stub.setEvent("TransactionRejected", Buffer.from(JSON.stringify({ txId: id })));
    return JSON.stringify(record);
  }

  async ConfirmReceipt(ctx, txId, receiverOrg, receivedQuantity, timestamp) {
    const id = this._requireNonEmpty(txId, "txId");
    const raw = await ctx.stub.getState(id);
    if (!raw || raw.length === 0) {
      throw new Error(`Transaction ${id} not found.`);
    }

    const record = JSON.parse(raw.toString());
    if (record.approvalStatus !== "APPROVED") {
      throw new Error(`Cannot confirm receipt: transaction ${id} status is ${record.approvalStatus}.`);
    }
    if (record.receiverOrg !== this._requireNonEmpty(receiverOrg, "receiverOrg")) {
      throw new Error("Only the designated receiver organization can confirm receipt on-chain.");
    }

    const recQty = Number(receivedQuantity);
    if (!Number.isFinite(recQty) || recQty <= 0 || recQty > record.quantity) {
      throw new Error("Invalid receivedQuantity.");
    }

    record.receiptConfirmed = true;
    record.receivedQuantity = recQty;
    record.receiptTimestamp = this._requireNonEmpty(timestamp, "timestamp");
    record.confirmedByMsp = ctx.clientIdentity.getMSPID();

    await ctx.stub.putState(id, Buffer.from(JSON.stringify(record)));
    ctx.stub.setEvent("ReceiptConfirmed", Buffer.from(JSON.stringify({ txId: id, recQty })));
    return JSON.stringify(record);
  }

  async GetTransactionById(ctx, txId) {
    const id = this._requireNonEmpty(txId, "txId");
    const raw = await ctx.stub.getState(id);
    if (!raw || raw.length === 0) {
      throw new Error(`Transaction ${id} does not exist.`);
    }
    return raw.toString();
  }

  async GetTransactionHistory(ctx, txId) {
    const id = this._requireNonEmpty(txId, "txId");
    const iterator = await ctx.stub.getHistoryForKey(id);
    const history = [];
    while (true) {
      const res = await iterator.next();
      if (res.value) {
        history.push({
          txId: res.value.txId,
          timestamp: res.value.timestamp,
          isDelete: res.value.isDelete,
          value: res.value.value.toString("utf8") ? JSON.parse(res.value.value.toString("utf8")) : null,
        });
      }
      if (res.done) {
        await iterator.close();
        break;
      }
    }
    return JSON.stringify(history);
  }

  async GetMedicineTraceability(ctx, regNo, batchNumber) {
    const targetReg = this._requireNonEmpty(regNo, "regNo").toUpperCase();
    const targetBatch = batchNumber ? String(batchNumber).trim().toUpperCase() : "";

    const iterator = await ctx.stub.getStateByRange("", "");
    const matches = [];
    while (true) {
      const res = await iterator.next();
      if (res.value && res.value.value) {
        try {
          const item = JSON.parse(res.value.value.toString("utf8"));
          if (item.docType === "transaction" && item.regNo === targetReg) {
            if (!targetBatch || item.batchNumber === targetBatch) {
              matches.push(item);
            }
          }
        } catch {
          // Ignore non-JSON state entries
        }
      }
      if (res.done) {
        await iterator.close();
        break;
      }
    }

    matches.sort((a, b) => String(a.timestamp).localeCompare(String(b.timestamp)));
    return JSON.stringify(matches);
  }
}

module.exports = PharmaChainContract;
