"use strict";

require("dotenv").config();

const express = require("express");
const { connectToFabric, closeFabricConnection } = require("./fabricGateway");

const app = express();
const port = process.env.PORT || 3000;

app.use(express.json());

function sendError(res, error) {
  return res.status(500).json({
    error: error.message || "Unexpected server error",
  });
}

app.get("/health", (req, res) => {
  res.json({ status: "ok" });
});

// POST /registry
// Calls AddDrugToRegistry on the registry chaincode.
app.post("/registry", async (req, res) => {
  try {
    const { brand, manufacturer, regNo, country, validation } = req.body;
    const { registryContract } = await connectToFabric();

    const result = await registryContract.submitTransaction(
      "AddDrugToRegistry",
      brand,
      manufacturer,
      regNo,
      country,
      validation
    );

    res.status(201).json(JSON.parse(result.toString()));
  } catch (error) {
    sendError(res, error);
  }
});

// GET /registry/:regNo
// Calls GetDrugByRegNo on the registry chaincode.
app.get("/registry/:regNo", async (req, res) => {
  try {
    const { regNo } = req.params;
    const { registryContract } = await connectToFabric();

    const result = await registryContract.evaluateTransaction("GetDrugByRegNo", regNo);
    res.json(JSON.parse(result.toString()));
  } catch (error) {
    sendError(res, error);
  }
});

// POST /transaction
// Calls RecordTransaction on the transaction chaincode.
app.post("/transaction", async (req, res) => {
  try {
    const { txId, regNo, sender, receiver, quantity, dateSent, status } = req.body;
    const { transactionContract } = await connectToFabric();

    const result = await transactionContract.submitTransaction(
      "RecordTransaction",
      txId,
      regNo,
      sender,
      receiver,
      String(quantity),
      dateSent,
      status
    );

    res.status(201).json(JSON.parse(result.toString()));
  } catch (error) {
    sendError(res, error);
  }
});

// GET /transaction/history/:regNo
// Calls GetTransactionHistory on the transaction chaincode.
app.get("/transaction/history/:regNo", async (req, res) => {
  try {
    const { regNo } = req.params;
    const { transactionContract } = await connectToFabric();

    const result = await transactionContract.evaluateTransaction("GetTransactionHistory", regNo);
    res.json(JSON.parse(result.toString()));
  } catch (error) {
    sendError(res, error);
  }
});

// GET /transactions/recent?limit=10
// Calls GetAllTransactions and returns the newest records first.
app.get("/transactions/recent", async (req, res) => {
  try {
    const limit = Number(req.query.limit || 10);
    const { transactionContract } = await connectToFabric();

    const result = await transactionContract.evaluateTransaction("GetAllTransactions");
    const parsed = JSON.parse(result.toString());

    const recent = parsed
      .map((item) => item.Record)
      .sort((left, right) => String(right.dateSent).localeCompare(String(left.dateSent)))
      .slice(0, limit);

    res.json(recent);
  } catch (error) {
    sendError(res, error);
  }
});

const server = app.listen(port, () => {
  console.log(`API bridge listening on http://localhost:${port}`);
});

process.on("SIGINT", async () => {
  await closeFabricConnection();
  server.close(() => process.exit(0));
});

process.on("SIGTERM", async () => {
  await closeFabricConnection();
  server.close(() => process.exit(0));
});
