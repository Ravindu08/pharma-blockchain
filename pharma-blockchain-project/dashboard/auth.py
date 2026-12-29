"""Authentication and Role-Based Access Control (RBAC) for PharmaChain AI."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

PIPELINE_DIR = Path(__file__).resolve().parents[1] / "integration" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from ledger_store import (  # noqa: E402
    DEFAULT_DB_PATH,
    _connect,
    _utc_now,
    add_organization,
    hash_password,
    initialize_store,
    normalize_text,
    verify_password,
)


VALID_ROLES = ("NMRA", "PRODUCER", "DISTRIBUTOR", "PHARMACIST")


def authenticate_user(username: str, password: str, db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    """Validate credentials and return user + organization profile."""
    initialize_store(db_path)
    clean_username = username.strip().lower()
    if not clean_username or not password:
        return None

    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.user_id, u.username, u.password_hash, u.full_name, u.role,
                   o.org_id, o.org_name, o.org_type, o.license_no
            FROM users u
            JOIN organizations o ON u.org_id = o.org_id
            WHERE LOWER(u.username) = ?
            """,
            (clean_username,),
        ).fetchone()

    if not row or not verify_password(password, row["password_hash"]):
        return None

    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "role": row["role"],
        "org_id": row["org_id"],
        "org_name": row["org_name"],
        "org_type": row["org_type"],
        "license_no": row["license_no"],
    }


def register_user(
    username: str,
    password: str,
    full_name: str,
    role: str,
    org_name: str,
    license_no: str = "",
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Create a new user account linked to an organization."""
    initialize_store(db_path)
    clean_username = username.strip().lower()
    norm_role = normalize_text(role)
    if not clean_username or len(password) < 4:
        raise ValueError("Username is required and password must be at least 4 characters.")
    if norm_role not in VALID_ROLES:
        raise ValueError(f"Role must be one of: {', '.join(VALID_ROLES)}")
    if not full_name.strip() or not org_name.strip():
        raise ValueError("Full name and Organization name are required.")

    with _connect(db_path) as conn:
        existing = conn.execute("SELECT user_id FROM users WHERE LOWER(username) = ?", (clean_username,)).fetchone()
        if existing:
            raise ValueError(f"Username '{clean_username}' is already taken.")

    org = add_organization(org_name=org_name, org_type=norm_role, license_no=license_no, db_path=db_path)
    user_id = f"USR-{uuid4().hex[:8].upper()}"
    pw_hash = hash_password(password)

    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO users (user_id, username, password_hash, full_name, role, org_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, clean_username, pw_hash, full_name.strip(), norm_role, org["org_id"], _utc_now()),
        )
        conn.commit()

    return {
        "user_id": user_id,
        "username": clean_username,
        "full_name": full_name.strip(),
        "role": norm_role,
        "org_id": org["org_id"],
        "org_name": org["org_name"],
        "org_type": org["org_type"],
        "license_no": org["license_no"],
    }


def get_demo_accounts() -> list[dict[str, str]]:
    """Return seeded demo accounts for quick Viva / Defense demonstration."""
    return [
        {"label": "🏛️ NMRA Officer", "username": "nmra_officer", "role": "NMRA", "org": "NMRA SRI LANKA"},
        {"label": "🏭 Manufacturer (Concept)", "username": "concept_mfg", "role": "PRODUCER", "org": "CONCEPT PHARMACEUTICALS LTD"},
        {"label": "🚚 SPC (State Pharma)", "username": "spc_admin", "role": "DISTRIBUTOR", "org": "STATE PHARMACEUTICALS CORPORATION (SPC)"},
        {"label": "🏥 MSD (Medical Supplies)", "username": "msd_admin", "role": "DISTRIBUTOR", "org": "MEDICAL SUPPLIES DIVISION (MSD)"},
        {"label": "🚚 Sofcare (Distributor)", "username": "sofcare_dist", "role": "DISTRIBUTOR", "org": "SOFCARE INTERNATIONAL (PVT) LTD"},
        {"label": "💊 Osusala Pharmacy", "username": "osusala_pharm", "role": "PHARMACIST", "org": "OSUSALA PHARMACY"},
    ]
