const fs = require("fs");
const path = require("path");
const bcrypt = require("bcryptjs");
const { PrismaClient } = require("@prisma/client");

const prisma = new PrismaClient();

function parseCsvLine(line) {
  const fields = [];
  let current = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      fields.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  fields.push(current.trim());
  return fields;
}

async function seedOrganizationsAndUsers() {
  const orgDefs = [
    { name: "PharmaChain System Admin", type: "ADMIN", fabricMspId: "AdminMSP", address: "Colombo 10" },
    { name: "Maker's Pharma (Pvt) Ltd [Demo Agent]", type: "AGENT", fabricMspId: "AgentMSP", address: "Colombo 02" },
    { name: "State Pharmaceuticals Corporation [Demo Distributor]", type: "DISTRIBUTOR", fabricMspId: "DistributorMSP", address: "Colombo 07" },
    { name: "Seeduwa Community Pharmacy [Demo Pharmacy]", type: "PHARMACY", fabricMspId: "PharmacyMSP", address: "Seeduwa" },
  ];

  const orgMap = {};
  for (const org of orgDefs) {
    const record = await prisma.organization.upsert({
      where: { name: org.name },
      update: { type: org.type, fabricMspId: org.fabricMspId, address: org.address },
      create: org,
    });
    orgMap[org.type] = record;
  }

  const demoPassword = process.env.DEMO_SEED_PASSWORD || "DemoUser@2026";
  const passwordHash = await bcrypt.hash(demoPassword, 12);

  const demoUsers = [
    { email: "admin@pharmachain.local", fullName: "Demo System Admin", role: "ADMIN", orgType: "ADMIN" },
    { email: "agent@pharmachain.local", fullName: "Demo Local Agent", role: "AGENT", orgType: "AGENT" },
    { email: "distributor@pharmachain.local", fullName: "Demo SPC Distributor", role: "DISTRIBUTOR", orgType: "DISTRIBUTOR" },
    { email: "pharmacy@pharmachain.local", fullName: "Demo Seeduwa Pharmacy", role: "PHARMACY", orgType: "PHARMACY" },
  ];

  for (const u of demoUsers) {
    await prisma.user.upsert({
      where: { email: u.email },
      update: {
        fullName: u.fullName,
        role: u.role,
        organizationId: orgMap[u.orgType].id,
        isActive: true,
      },
      create: {
        email: u.email,
        fullName: u.fullName,
        passwordHash,
        role: u.role,
        organizationId: orgMap[u.orgType].id,
        isActive: true,
      },
    });
  }

  console.log(`[Seed] Organizations (${orgDefs.length}) & Demo Users (${demoUsers.length}) ready.`);
}

async function seedRealNmraMedicines() {
  const csvPath = path.resolve(__dirname, "../../ai-service/data/nmra_clean.csv");
  if (!fs.existsSync(csvPath)) {
    console.warn(`[Seed] NMRA CSV not found at ${csvPath}; skipping medicine seed.`);
    return;
  }

  const content = fs.readFileSync(csvPath, "utf8").replace(/^\uFEFF/, "");
  const lines = content.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) return;

  const headers = parseCsvLine(lines[0]).map((h) => h.toUpperCase());
  const idx = {
    generic: headers.indexOf("GENERIC"),
    brand: headers.indexOf("BRAND"),
    dosage: headers.indexOf("DOSAGE"),
    packSize: headers.indexOf("PACK SIZE"),
    packType: headers.indexOf("PACK TYPE"),
    manufacturer: headers.indexOf("MANUFACTURE"),
    country: headers.indexOf("COUNTRY"),
    agent: headers.indexOf("AGENT"),
    regDate: headers.indexOf("REG.DATE"),
    regNo: headers.indexOf("REG.NO"),
    validation: headers.indexOf("VALIDATION"),
  };

  const rows = [];
  const seenRegNos = new Set();
  for (let i = 1; i < lines.length; i++) {
    const cols = parseCsvLine(lines[i]);
    const regNo = (cols[idx.regNo] || "").toUpperCase();
    if (!regNo || seenRegNos.has(regNo)) continue;
    seenRegNos.add(regNo);

    rows.push({
      regNo,
      genericName: (idx.generic >= 0 ? cols[idx.generic] : "") || cols[idx.brand] || "N/A",
      brandName: (idx.brand >= 0 ? cols[idx.brand] : "") || "N/A",
      dosage: idx.dosage >= 0 ? cols[idx.dosage] || null : null,
      packSize: idx.packSize >= 0 ? cols[idx.packSize] || null : null,
      packType: idx.packType >= 0 ? cols[idx.packType] || null : null,
      manufacturer: (idx.manufacturer >= 0 ? cols[idx.manufacturer] : "") || "UNKNOWN",
      country: (idx.country >= 0 ? cols[idx.country] : "") || "UNKNOWN",
      localAgent: idx.agent >= 0 ? cols[idx.agent] || null : null,
      regDate: idx.regDate >= 0 ? cols[idx.regDate] || null : null,
      regStatus: (idx.validation >= 0 ? cols[idx.validation] : "") || "VALID",
    });
  }

  const batchSize = 500;
  let inserted = 0;
  for (let i = 0; i < rows.length; i += batchSize) {
    const chunk = rows.slice(i, i + batchSize);
    const res = await prisma.medicine.createMany({
      data: chunk,
      skipDuplicates: true,
    });
    inserted += res.count;
  }

  console.log(`[Seed] Real NMRA medicines processed: ${rows.length} (newly inserted: ${inserted}).`);
}

async function main() {
  await seedOrganizationsAndUsers();
  await seedRealNmraMedicines();
}

main()
  .catch((err) => {
    console.error("[Seed Error]", err);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
