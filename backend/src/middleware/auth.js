const jwt = require("jsonwebtoken");
const prisma = require("../lib/prisma");

function getJwtSecret() {
  const secret = process.env.JWT_SECRET;
  if (!secret) {
    throw new Error("JWT_SECRET environment variable is not configured.");
  }
  return secret;
}

/**
 * Verify Bearer JWT and attach active user + organization to req.user.
 */
async function authenticate(req, res, next) {
  const authHeader = req.headers.authorization || "";
  if (!authHeader.startsWith("Bearer ")) {
    return res.status(401).json({ error: "Authentication required." });
  }

  const token = authHeader.slice(7).trim();
  try {
    const payload = jwt.verify(token, getJwtSecret());
    const user = await prisma.user.findUnique({
      where: { id: payload.sub },
      select: {
        id: true,
        email: true,
        fullName: true,
        role: true,
        isActive: true,
        organizationId: true,
        organization: {
          select: { id: true, name: true, type: true, fabricMspId: true },
        },
      },
    });

    if (!user || !user.isActive) {
      return res.status(401).json({ error: "Invalid or deactivated user account." });
    }

    req.user = user;
    return next();
  } catch {
    return res.status(401).json({ error: "Invalid or expired token." });
  }
}

/**
 * Enforce Role-Based Access Control (RBAC).
 */
function authorize(...allowedRoles) {
  return (req, res, next) => {
    if (!req.user) {
      return res.status(401).json({ error: "Authentication required." });
    }
    if (!allowedRoles.includes(req.user.role)) {
      return res.status(403).json({
        error: `Forbidden: requires one of [${allowedRoles.join(", ")}].`,
      });
    }
    return next();
  };
}

module.exports = { authenticate, authorize, getJwtSecret };
