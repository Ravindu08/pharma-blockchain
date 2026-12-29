const prisma = require("./prisma");

/**
 * Record an immutable audit log entry for security and regulatory traceability.
 */
async function recordAudit({ userId = null, action, entity, entityId = null, metadata = null, ipAddress = null }) {
  try {
    await prisma.auditLog.create({
      data: {
        userId,
        action,
        entity,
        entityId,
        metadata,
        ipAddress,
      },
    });
  } catch (err) {
    console.error("[AuditLog] Failed to record audit:", err.message);
  }
}

module.exports = { recordAudit };
