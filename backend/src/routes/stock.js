const express = require("express");
const prisma = require("../lib/prisma");
const { authenticate, authorize } = require("../middleware/auth");

const router = express.Router();

// GET /api/stock
router.get("/", authenticate, authorize("DISTRIBUTOR", "PHARMACY", "ADMIN"), async (req, res) => {
  const where = {};
  if (req.user.role !== "ADMIN") {
    if (!req.user.organizationId) {
      return res.json({ stock: [] });
    }
    where.organizationId = req.user.organizationId;
  }

  const stock = await prisma.stock.findMany({
    where,
    orderBy: [{ availableQty: "asc" }, { expiryDate: "asc" }],
    include: {
      medicine: { select: { regNo: true, brandName: true, genericName: true, manufacturer: true } },
      organization: { select: { id: true, name: true, type: true } },
      movements: {
        orderBy: { createdAt: "desc" },
        take: 10,
      },
    },
  });

  return res.json({ stock });
});

module.exports = router;
