const express = require("express");
const bcrypt = require("bcryptjs");
const { z } = require("zod");
const prisma = require("../lib/prisma");
const { authenticate, authorize } = require("../middleware/auth");
const { recordAudit } = require("../lib/audit");

const router = express.Router();

const createUserSchema = z.object({
  email: z.string().email(),
  fullName: z.string().min(2).max(120),
  password: z.string().min(6).max(100),
  role: z.enum(["AGENT", "DISTRIBUTOR", "PHARMACY", "ADMIN"]),
  organizationId: z.string().uuid().optional().nullable(),
});

const updateUserSchema = z.object({
  fullName: z.string().min(2).max(120).optional(),
  role: z.enum(["AGENT", "DISTRIBUTOR", "PHARMACY", "ADMIN"]).optional(),
  organizationId: z.string().uuid().optional().nullable(),
  isActive: z.boolean().optional(),
});

// All routes in /api/users require ADMIN role
router.use(authenticate, authorize("ADMIN"));

// GET /api/users/organizations
router.get("/organizations", async (_req, res) => {
  const organizations = await prisma.organization.findMany({
    orderBy: { name: "asc" },
  });
  return res.json({ organizations });
});

// GET /api/users
router.get("/", async (_req, res) => {
  const users = await prisma.user.findMany({
    orderBy: { createdAt: "desc" },
    select: {
      id: true,
      email: true,
      fullName: true,
      role: true,
      isActive: true,
      organizationId: true,
      organization: { select: { id: true, name: true, type: true } },
      createdAt: true,
    },
  });
  return res.json({ users });
});

// POST /api/users
router.post("/", async (req, res) => {
  const parsed = createUserSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid user payload.", details: parsed.error.flatten() });
  }

  const email = parsed.data.email.trim().toLowerCase();
  const existing = await prisma.user.findUnique({ where: { email } });
  if (existing) {
    return res.status(409).json({ error: "A user with this email already exists." });
  }

  const passwordHash = await bcrypt.hash(parsed.data.password, 12);
  const created = await prisma.user.create({
    data: {
      email,
      fullName: parsed.data.fullName.trim(),
      passwordHash,
      role: parsed.data.role,
      organizationId: parsed.data.organizationId || null,
    },
    select: {
      id: true,
      email: true,
      fullName: true,
      role: true,
      isActive: true,
      organization: { select: { id: true, name: true, type: true } },
      createdAt: true,
    },
  });

  await recordAudit({
    userId: req.user.id,
    action: "USER_CREATED",
    entity: "User",
    entityId: created.id,
    metadata: { email: created.email, role: created.role },
    ipAddress: req.ip,
  });

  return res.status(201).json({ user: created });
});

// PATCH /api/users/:id
router.patch("/:id", async (req, res) => {
  const parsed = updateUserSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid update payload.", details: parsed.error.flatten() });
  }

  const target = await prisma.user.findUnique({ where: { id: req.params.id } });
  if (!target) {
    return res.status(404).json({ error: "User not found." });
  }

  const updated = await prisma.user.update({
    where: { id: req.params.id },
    data: parsed.data,
    select: {
      id: true,
      email: true,
      fullName: true,
      role: true,
      isActive: true,
      organizationId: true,
      organization: { select: { id: true, name: true, type: true } },
    },
  });

  await recordAudit({
    userId: req.user.id,
    action: "USER_UPDATED",
    entity: "User",
    entityId: updated.id,
    metadata: parsed.data,
    ipAddress: req.ip,
  });

  return res.json({ user: updated });
});

module.exports = router;
