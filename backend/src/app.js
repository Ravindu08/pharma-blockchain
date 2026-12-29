const express = require("express");
const cors = require("cors");
const helmet = require("helmet");
const rateLimit = require("express-rate-limit");

const authRoutes = require("./routes/auth");
const userRoutes = require("./routes/users");
const medicineRoutes = require("./routes/medicines");
const transactionRoutes = require("./routes/transactions");
const stockRoutes = require("./routes/stock");
const reportRoutes = require("./routes/reports");
const { authenticate, authorize } = require("./middleware/auth");
const prisma = require("./lib/prisma");

const app = express();

app.use(helmet());
app.use(
  cors({
    origin: process.env.CORS_ORIGIN || "http://localhost:5173",
    credentials: true,
  })
);
app.use(
  rateLimit({
    windowMs: 15 * 60 * 1000,
    max: 500,
    standardHeaders: true,
    legacyHeaders: false,
  })
);
app.use(express.json({ limit: "2mb" }));

app.get("/api/health", async (_req, res) => {
  try {
    await prisma.$queryRaw`SELECT 1`;
    res.json({ status: "ok", database: "connected" });
  } catch (err) {
    res.status(503).json({ status: "degraded", database: "disconnected", error: err.message });
  }
});

app.use("/api/auth", authRoutes);
app.use("/api/users", userRoutes);
app.use("/api/medicines", medicineRoutes);
app.use("/api/transactions", transactionRoutes);
app.use("/api/stock", stockRoutes);
app.use("/api/reports", reportRoutes);

// Admin Audit Logs summary endpoint
app.get("/api/audit-logs", authenticate, authorize("ADMIN"), async (_req, res) => {
  const logs = await prisma.auditLog.findMany({
    orderBy: { createdAt: "desc" },
    take: 50,
    include: {
      user: { select: { email: true, fullName: true, role: true } },
    },
  });
  res.json({ logs });
});

app.use((err, _req, res, _next) => {
  console.error("[API Error]", err);
  res.status(err.status || 500).json({
    error: err.message || "Internal server error.",
  });
});

module.exports = app;
