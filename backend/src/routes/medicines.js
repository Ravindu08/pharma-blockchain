const express = require("express");
const multer = require("multer");
const XLSX = require("xlsx");
const prisma = require("../lib/prisma");
const { authenticate, authorize } = require("../middleware/auth");
const { recordAudit } = require("../lib/audit");

const router = express.Router();
const upload = multer({ storage: multer.memoryStorage(), limits: { fileSize: 15 * 1024 * 1024 } });

// GET /api/medicines/filters (Public)
router.get("/filters", async (_req, res) => {
  const [manufacturers, countries, total] = await Promise.all([
    prisma.medicine.findMany({
      distinct: ["manufacturer"],
      select: { manufacturer: true },
      orderBy: { manufacturer: "asc" },
      take: 250,
    }),
    prisma.medicine.findMany({
      distinct: ["country"],
      select: { country: true },
      orderBy: { country: "asc" },
    }),
    prisma.medicine.count(),
  ]);

  return res.json({
    totalMedicines: total,
    manufacturers: manufacturers.map((m) => m.manufacturer).filter(Boolean),
    countries: countries.map((c) => c.country).filter(Boolean),
  });
});

// GET /api/medicines (Public catalogue search & filter)
router.get("/", async (req, res) => {
  const q = String(req.query.q || "").trim();
  const manufacturer = String(req.query.manufacturer || "").trim();
  const country = String(req.query.country || "").trim();
  const page = Math.max(1, parseInt(String(req.query.page || "1"), 10) || 1);
  const limit = Math.min(50, Math.max(1, parseInt(String(req.query.limit || "20"), 10) || 20));

  const where = {};
  if (q) {
    where.OR = [
      { brandName: { contains: q, mode: "insensitive" } },
      { genericName: { contains: q, mode: "insensitive" } },
      { regNo: { contains: q, mode: "insensitive" } },
    ];
  }
  if (manufacturer) {
    where.manufacturer = { equals: manufacturer, mode: "insensitive" };
  }
  if (country) {
    where.country = { equals: country, mode: "insensitive" };
  }

  const [items, total] = await Promise.all([
    prisma.medicine.findMany({
      where,
      orderBy: { brandName: "asc" },
      skip: (page - 1) * limit,
      take: limit,
    }),
    prisma.medicine.count({ where }),
  ]);

  return res.json({
    items,
    pagination: {
      page,
      limit,
      total,
      totalPages: Math.max(1, Math.ceil(total / limit)),
    },
  });
});

// GET /api/medicines/:regNo (Public detail)
router.get("/:regNo", async (req, res) => {
  const medicine = await prisma.medicine.findUnique({
    where: { regNo: req.params.regNo.trim().toUpperCase() },
  });
  if (!medicine) {
    return res.status(404).json({ error: "Medicine registration record not found." });
  }
  return res.json({ medicine });
});

// POST /api/medicines/import (ADMIN only: CSV / XLS / XLSX NMRA import)
router.post("/import", authenticate, authorize("ADMIN"), upload.single("file"), async (req, res) => {
  if (!req.file) {
    return res.status(400).json({ error: "Please attach a CSV, XLS, or XLSX file under field 'file'." });
  }

  try {
    const workbook = XLSX.read(req.file.buffer, { type: "buffer" });
    const firstSheet = workbook.SheetNames[0];
    const rawRows = XLSX.utils.sheet_to_json(workbook.Sheets[firstSheet], { defval: "" });

    const normalizeKey = (obj, candidates) => {
      const entries = Object.entries(obj).map(([k, v]) => [k.trim().toUpperCase().replace(/\.$/, ""), String(v ?? "").trim()]);
      for (const cand of candidates) {
        const found = entries.find(([k]) => k === cand);
        if (found && found[1]) return found[1];
      }
      return "";
    };

    const parsedRows = [];
    const seen = new Set();
    for (const row of rawRows) {
      const regNo = normalizeKey(row, ["REG.NO", "REG NO", "REGISTRATION_NUMBER", "REGNO"]).toUpperCase();
      if (!regNo || seen.has(regNo)) continue;
      seen.add(regNo);

      const brandName = normalizeKey(row, ["BRAND NAME", "BRAND", "BRAND_NAME"]) || "N/A";
      const genericName = normalizeKey(row, ["GENERIC NAME", "GENERIC", "GENERIC_NAME"]) || brandName;

      parsedRows.push({
        regNo,
        genericName,
        brandName,
        dosage: normalizeKey(row, ["DOSAGE"]) || null,
        packSize: normalizeKey(row, ["PACK SIZE", "PACK_SIZE"]) || null,
        packType: normalizeKey(row, ["PACK TYPE", "PACK_TYPE"]) || null,
        manufacturer: normalizeKey(row, ["MANUFACTURER", "MANUFACTURE"]) || "UNKNOWN",
        country: normalizeKey(row, ["COUNTRY"]) || "UNKNOWN",
        localAgent: normalizeKey(row, ["AGENT", "LOCAL AGENT", "LOCAL_AGENT"]) || null,
        regDate: normalizeKey(row, ["REG.DATE", "REG DATE", "REGISTRATION_DATE"]) || null,
        regStatus: normalizeKey(row, ["REG.TYPE", "VALIDATION", "REG_STATUS", "STATUS"]) || "VALID",
      });
    }

    if (parsedRows.length === 0) {
      return res.status(400).json({ error: "No valid NMRA medicine rows (with REG.NO) found in file." });
    }

    let insertedCount = 0;
    const batchSize = 500;
    for (let i = 0; i < parsedRows.length; i += batchSize) {
      const chunk = parsedRows.slice(i, i + batchSize);
      const result = await prisma.medicine.createMany({ data: chunk, skipDuplicates: true });
      insertedCount += result.count;
    }

    await recordAudit({
      userId: req.user.id,
      action: "NMRA_IMPORT",
      entity: "Medicine",
      metadata: {
        filename: req.file.originalname,
        totalParsed: parsedRows.length,
        newlyInserted: insertedCount,
      },
      ipAddress: req.ip,
    });

    return res.json({
      message: "NMRA medicine import completed.",
      totalParsed: parsedRows.length,
      newlyInserted: insertedCount,
      skippedDuplicates: parsedRows.length - insertedCount,
    });
  } catch (err) {
    return res.status(400).json({ error: `Failed to parse import file: ${err.message}` });
  }
});

module.exports = router;
