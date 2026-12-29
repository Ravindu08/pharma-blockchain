"""SQLite-backed persistent ledger and multi-hop supply chain store.

Provides local persistence for NMRA drug registrations, organizations, users,
batches, and multi-hop transactions when running standalone or alongside
Hyperledger Fabric.
"""

from __future__ import annotations

import csv
import hashlib
import json
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = Path(__file__).resolve().parent / "pharma_ledger.db"
NMRA_CSV_PATH = BASE_DIR / "ai" / "data" / "nmra_clean.csv"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def normalize_text(value: Any) -> str:
    """Standardize text to uppercase single-spaced format."""
    if value is None:
        return ""
    return " ".join(str(value).strip().upper().split())


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt_val = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_val.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt_val}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salt$hash string."""
    if "$" not in stored_hash:
        return False
    salt_val, expected_digest = stored_hash.split("$", 1)
    actual_hash = hash_password(password, salt=salt_val)
    return secrets.compare_digest(actual_hash, f"{salt_val}${expected_digest}")


def _connect(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def initialize_store(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Create tables if needed and seed baseline NMRA, org, user, and tx data."""
    with _connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS organizations (
                org_id TEXT PRIMARY KEY,
                org_name TEXT UNIQUE NOT NULL,
                org_type TEXT NOT NULL,
                license_no TEXT DEFAULT '',
                status TEXT DEFAULT 'ACTIVE',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL,
                org_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (org_id) REFERENCES organizations(org_id)
            );

            CREATE TABLE IF NOT EXISTS drugs (
                reg_no TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                manufacturer TEXT NOT NULL,
                country TEXT NOT NULL,
                validation TEXT NOT NULL,
                generic_name TEXT DEFAULT '',
                local_agent TEXT DEFAULT '',
                registered_by TEXT DEFAULT 'NMRA',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS batches (
                batch_no TEXT PRIMARY KEY,
                reg_no TEXT NOT NULL,
                producer_org TEXT NOT NULL,
                produced_quantity REAL NOT NULL,
                production_date TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                tx_id TEXT PRIMARY KEY,
                batch_no TEXT DEFAULT '',
                parent_tx_id TEXT DEFAULT '',
                reg_no TEXT NOT NULL,
                sender TEXT NOT NULL,
                receiver TEXT NOT NULL,
                quantity REAL NOT NULL,
                date_sent TEXT NOT NULL,
                status TEXT NOT NULL,
                receipt_confirmed INTEGER DEFAULT 0,
                confirmed_by TEXT DEFAULT '',
                confirmed_at TEXT DEFAULT '',
                reasons_json TEXT DEFAULT '[]',
                model_a_json TEXT DEFAULT '{}',
                model_b_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )

        # Seed NMRA drug registry only if empty
        drug_count = conn.execute("SELECT COUNT(*) FROM drugs").fetchone()[0]
        if drug_count == 0:
            _seed_drugs(conn)

        # Seed organizations and users only if empty
        org_count = conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0]
        if org_count == 0:
            _seed_orgs_and_users(conn)

        # Seed baseline batches & transactions only if empty
        tx_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        if tx_count == 0:
            _seed_batches_and_transactions(conn)

        conn.commit()


def _seed_drugs(conn: sqlite3.Connection) -> None:
    now = _utc_now()
    rows_to_insert: list[tuple[str, ...]] = []

    if NMRA_CSV_PATH.exists():
        with NMRA_CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                reg_no = normalize_text(row.get("REG.NO", ""))
                if not reg_no:
                    continue
                rows_to_insert.append(
                    (
                        reg_no,
                        normalize_text(row.get("BRAND", "")),
                        normalize_text(row.get("MANUFACTURE", "")),
                        normalize_text(row.get("COUNTRY", "")),
                        normalize_text(row.get("VALIDATION", "")),
                        normalize_text(row.get("GENERIC NAME", "")),
                        normalize_text(row.get("LOCAL AGENT", "")),
                        "NMRA SRI LANKA",
                        now,
                    )
                )

    # Ensure core test records are always present
    rows_to_insert.append(
        (
            "M007131",
            "ROSUVIL 5",
            "CONCEPT PHARMACEUTICALS LTD",
            "INDIA",
            "FULL",
            "ROSUVASTATIN TABLETS USP 5MG",
            "SOFCARE INTERNATIONAL (PVT) LTD",
            "NMRA SRI LANKA",
            now,
        )
    )
    rows_to_insert.append(
        (
            "M123456",
            "AMLOPIN 5",
            "APEX PHARMA LTD",
            "INDIA",
            "FULL",
            "AMLODIPINE TABLETS 5MG",
            "APEX PHARMA LTD",
            "NMRA SRI LANKA",
            now,
        )
    )

    conn.executemany(
        """
        INSERT OR IGNORE INTO drugs (
            reg_no, brand, manufacturer, country, validation,
            generic_name, local_agent, registered_by, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )


def _seed_orgs_and_users(conn: sqlite3.Connection) -> None:
    now = _utc_now()
    orgs = [
        ("ORG-NMRA", "NMRA SRI LANKA", "NMRA", "GOV-NMRA-001", "ACTIVE", now),
        ("ORG-CONCEPT", "CONCEPT PHARMACEUTICALS LTD", "PRODUCER", "MFG-IND-042", "ACTIVE", now),
        ("ORG-APEX", "APEX PHARMA LTD", "PRODUCER", "MFG-IND-088", "ACTIVE", now),
        ("ORG-SPC", "STATE PHARMACEUTICALS CORPORATION (SPC)", "DISTRIBUTOR", "DIST-SPC-001", "ACTIVE", now),
        ("ORG-MSD", "MEDICAL SUPPLIES DIVISION (MSD)", "DISTRIBUTOR", "DIST-MSD-002", "ACTIVE", now),
        ("ORG-SOFCARE", "SOFCARE INTERNATIONAL (PVT) LTD", "DISTRIBUTOR", "DIST-PVT-105", "ACTIVE", now),
        ("ORG-OSUSALA", "OSUSALA PHARMACY", "PHARMACIST", "PHARM-OSU-011", "ACTIVE", now),
        ("ORG-NHSL", "NATIONAL HOSPITAL COLOMBO", "PHARMACIST", "HOSP-NHSL-001", "ACTIVE", now),
        ("ORG-CITY", "CITY PHARMACY", "PHARMACIST", "PHARM-CTY-024", "ACTIVE", now),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO organizations (org_id, org_name, org_type, license_no, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        orgs,
    )

    default_pw = hash_password("pharma123")
    users = [
        ("USR-NMRA-1", "nmra_officer", default_pw, "Dr. N. Perera (NMRA)", "NMRA", "ORG-NMRA", now),
        ("USR-MFG-1", "concept_mfg", default_pw, "Concept Pharma Export", "PRODUCER", "ORG-CONCEPT", now),
        ("USR-SPC-1", "spc_admin", default_pw, "SPC Supply Manager", "DISTRIBUTOR", "ORG-SPC", now),
        ("USR-MSD-1", "msd_admin", default_pw, "MSD Distribution Officer", "DISTRIBUTOR", "ORG-MSD", now),
        ("USR-DIST-1", "sofcare_dist", default_pw, "Sofcare Logistics", "DISTRIBUTOR", "ORG-SOFCARE", now),
        ("USR-PHM-1", "osusala_pharm", default_pw, "Osusala Chief Pharmacist", "PHARMACIST", "ORG-OSUSALA", now),
        ("USR-PHM-2", "nhsl_pharm", default_pw, "NHSL Chief Pharmacist", "PHARMACIST", "ORG-NHSL", now),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO users (user_id, username, password_hash, full_name, role, org_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        users,
    )


def _seed_batches_and_transactions(conn: sqlite3.Connection) -> None:
    now = _utc_now()
    batches = [
        ("BATCH-M007131-001", "M007131", "CONCEPT PHARMACEUTICALS LTD", 10000.0, "2024-12-01", now),
        ("BATCH-M123456-001", "M123456", "APEX PHARMA LTD", 5000.0, "2024-12-01", now),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO batches (batch_no, reg_no, producer_org, produced_quantity, production_date, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        batches,
    )

    txs = [
        ("TX-001", "BATCH-M007131-001", "", "M007131", "SOFCARE INTERNATIONAL (PVT) LTD", "OSUSALA PHARMACY", 3000.0, "2025-01-03", "Genuine", 1, "OSUSALA PHARMACY", "2025-01-04", "[]", "{}", "{}", now),
        ("TX-002", "BATCH-M007131-001", "", "M007131", "SOFCARE INTERNATIONAL (PVT) LTD", "CITY PHARMACY", 3200.0, "2025-01-08", "Genuine", 1, "CITY PHARMACY", "2025-01-09", "[]", "{}", "{}", now),
        ("TX-003", "BATCH-M007131-001", "", "M007131", "SOFCARE INTERNATIONAL (PVT) LTD", "OSUSALA PHARMACY", 2800.0, "2025-01-12", "Genuine", 0, "", "", "[]", "{}", "{}", now),
        ("TX-101", "BATCH-M123456-001", "", "M123456", "APEX PHARMA LTD", "OSUSALA PHARMACY", 480.0, "2025-01-03", "Genuine", 1, "OSUSALA PHARMACY", "2025-01-04", "[]", "{}", "{}", now),
        ("TX-102", "BATCH-M123456-001", "", "M123456", "APEX PHARMA LTD", "CITY PHARMACY", 500.0, "2025-01-08", "Genuine", 1, "CITY PHARMACY", "2025-01-09", "[]", "{}", "{}", now),
        ("TX-103", "BATCH-M123456-001", "", "M123456", "APEX PHARMA LTD", "NATIONAL HOSPITAL COLOMBO", 520.0, "2025-01-12", "Genuine", 0, "", "", "[]", "{}", "{}", now),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO transactions (
            tx_id, batch_no, parent_tx_id, reg_no, sender, receiver,
            quantity, date_sent, status, receipt_confirmed, confirmed_by,
            confirmed_at, reasons_json, model_a_json, model_b_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        txs,
    )


# ---------------------------------------------------------
# Drug Registry Operations
# ---------------------------------------------------------
def get_drug_by_reg_no(reg_no: str, db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    initialize_store(db_path)
    key = normalize_text(reg_no)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM drugs WHERE reg_no = ?", (key,)).fetchone()
    if not row:
        return None
    return {
        "docType": "drug",
        "regNo": row["reg_no"],
        "brand": row["brand"],
        "manufacturer": row["manufacturer"],
        "country": row["country"],
        "validation": row["validation"],
        "genericName": row["generic_name"],
        "localAgent": row["local_agent"],
        "registeredBy": row["registered_by"],
    }


def add_drug(
    brand: str,
    manufacturer: str,
    reg_no: str,
    country: str,
    validation: str,
    generic_name: str = "",
    local_agent: str = "",
    registered_by: str = "NMRA SRI LANKA",
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    initialize_store(db_path)
    norm_reg = normalize_text(reg_no)
    if not norm_reg:
        raise ValueError("Registration number (regNo) is required.")

    existing = get_drug_by_reg_no(norm_reg, db_path=db_path)
    if existing:
        raise ValueError(f"Drug with REG.NO '{norm_reg}' is already registered.")

    record = {
        "docType": "drug",
        "regNo": norm_reg,
        "brand": normalize_text(brand),
        "manufacturer": normalize_text(manufacturer),
        "country": normalize_text(country),
        "validation": normalize_text(validation),
        "genericName": normalize_text(generic_name),
        "localAgent": normalize_text(local_agent),
        "registeredBy": normalize_text(registered_by),
    }

    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO drugs (
                reg_no, brand, manufacturer, country, validation,
                generic_name, local_agent, registered_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["regNo"],
                record["brand"],
                record["manufacturer"],
                record["country"],
                record["validation"],
                record["genericName"],
                record["localAgent"],
                record["registeredBy"],
                _utc_now(),
            ),
        )
        conn.commit()
    return record


def search_drugs(query: str = "", limit: int = 50, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    initialize_store(db_path)
    q = f"%{normalize_text(query)}%"
    with _connect(db_path) as conn:
        if query.strip():
            rows = conn.execute(
                """
                SELECT reg_no, brand, manufacturer, country, validation, generic_name, local_agent
                FROM drugs
                WHERE reg_no LIKE ? OR brand LIKE ? OR manufacturer LIKE ? OR generic_name LIKE ?
                ORDER BY created_at DESC, reg_no ASC
                LIMIT ?
                """,
                (q, q, q, q, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT reg_no, brand, manufacturer, country, validation, generic_name, local_agent
                FROM drugs
                ORDER BY created_at DESC, reg_no ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def count_drugs(db_path: Path = DEFAULT_DB_PATH) -> int:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        return int(conn.execute("SELECT COUNT(*) FROM drugs").fetchone()[0])


# ---------------------------------------------------------
# Organization Operations
# ---------------------------------------------------------
def list_organizations(org_type: str | None = None, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        if org_type:
            rows = conn.execute(
                "SELECT * FROM organizations WHERE org_type = ? ORDER BY org_name ASC",
                (normalize_text(org_type),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM organizations ORDER BY org_type, org_name ASC").fetchall()
    return [dict(r) for r in rows]


def add_organization(org_name: str, org_type: str, license_no: str = "", db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    initialize_store(db_path)
    norm_name = normalize_text(org_name)
    norm_type = normalize_text(org_type)
    if not norm_name or norm_type not in {"NMRA", "PRODUCER", "DISTRIBUTOR", "PHARMACIST"}:
        raise ValueError("Valid organization name and type (NMRA, PRODUCER, DISTRIBUTOR, PHARMACIST) are required.")

    with _connect(db_path) as conn:
        existing = conn.execute("SELECT * FROM organizations WHERE org_name = ?", (norm_name,)).fetchone()
        if existing:
            return dict(existing)
        org_id = f"ORG-{uuid4().hex[:8].upper()}"
        now = _utc_now()
        conn.execute(
            "INSERT INTO organizations (org_id, org_name, org_type, license_no, status, created_at) VALUES (?, ?, ?, ?, 'ACTIVE', ?)",
            (org_id, norm_name, norm_type, normalize_text(license_no), now),
        )
        conn.commit()
        return {
            "org_id": org_id,
            "org_name": norm_name,
            "org_type": norm_type,
            "license_no": normalize_text(license_no),
            "status": "ACTIVE",
            "created_at": now,
        }


# ---------------------------------------------------------
# Batch & Multi-Hop Balance Operations
# ---------------------------------------------------------
def create_batch(
    batch_no: str,
    reg_no: str,
    producer_org: str,
    produced_quantity: float,
    production_date: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    initialize_store(db_path)
    norm_batch = normalize_text(batch_no)
    norm_reg = normalize_text(reg_no)
    norm_prod = normalize_text(producer_org)
    if not norm_batch or not norm_reg or produced_quantity <= 0:
        raise ValueError("batch_no, reg_no, and positive produced_quantity are required.")

    with _connect(db_path) as conn:
        existing = conn.execute("SELECT batch_no FROM batches WHERE batch_no = ?", (norm_batch,)).fetchone()
        if existing:
            raise ValueError(f"Batch '{norm_batch}' already exists.")
        now = _utc_now()
        conn.execute(
            "INSERT INTO batches (batch_no, reg_no, producer_org, produced_quantity, production_date, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (norm_batch, norm_reg, norm_prod, float(produced_quantity), str(production_date), now),
        )
        conn.commit()
    return get_batch(norm_batch, db_path=db_path)  # type: ignore[return-value]


def get_batch(batch_no: str, db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM batches WHERE batch_no = ?", (normalize_text(batch_no),)).fetchone()
    return dict(row) if row else None


def list_batches(producer_org: str | None = None, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        if producer_org:
            rows = conn.execute(
                "SELECT * FROM batches WHERE producer_org = ? ORDER BY created_at DESC",
                (normalize_text(producer_org),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM batches ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_org_batch_balance(org_name: str, batch_no: str, db_path: Path = DEFAULT_DB_PATH) -> dict[str, float]:
    """Compute available stock balance of a batch held by an organization."""
    initialize_store(db_path)
    norm_org = normalize_text(org_name)
    norm_batch = normalize_text(batch_no)
    if not norm_batch:
        return {"inflow": 0.0, "outflow": 0.0, "available": 0.0}

    with _connect(db_path) as conn:
        batch = conn.execute("SELECT * FROM batches WHERE batch_no = ?", (norm_batch,)).fetchone()
        if batch and normalize_text(batch["producer_org"]) == norm_org:
            inflow = float(batch["produced_quantity"])
        else:
            row_in = conn.execute(
                """
                SELECT COALESCE(SUM(quantity), 0) AS total_in
                FROM transactions
                WHERE batch_no = ? AND receiver = ? AND status = 'Genuine'
                """,
                (norm_batch, norm_org),
            ).fetchone()
            inflow = float(row_in["total_in"]) if row_in else 0.0

        row_out = conn.execute(
            """
            SELECT COALESCE(SUM(quantity), 0) AS total_out
            FROM transactions
            WHERE batch_no = ? AND sender = ? AND status = 'Genuine'
            """,
            (norm_batch, norm_org),
        ).fetchone()
        outflow = float(row_out["total_out"]) if row_out else 0.0

    return {
        "inflow": inflow,
        "outflow": outflow,
        "available": max(0.0, inflow - outflow),
    }


def get_org_held_batches(org_name: str, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return all batches where the organization has received or produced stock."""
    initialize_store(db_path)
    norm_org = normalize_text(org_name)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT DISTINCT b.batch_no, b.reg_no, b.producer_org, b.produced_quantity, b.production_date
            FROM batches b
            LEFT JOIN transactions t ON b.batch_no = t.batch_no
            WHERE b.producer_org = ? OR (t.receiver = ? AND t.status = 'Genuine')
            ORDER BY b.created_at DESC
            """,
            (norm_org, norm_org),
        ).fetchall()

    result: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        bal = get_org_batch_balance(norm_org, item["batch_no"], db_path=db_path)
        item["available_balance"] = bal["available"]
        item["inflow"] = bal["inflow"]
        item["outflow"] = bal["outflow"]
        result.append(item)
    return result


# ---------------------------------------------------------
# Transaction & Provenance Operations
# ---------------------------------------------------------
def record_transaction(
    tx_id: str,
    reg_no: str,
    sender: str,
    receiver: str,
    quantity: float,
    date_sent: str,
    status: str,
    batch_no: str = "",
    parent_tx_id: str = "",
    reasons: list[str] | None = None,
    model_a_check: dict[str, Any] | None = None,
    model_b_check: dict[str, Any] | None = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    initialize_store(db_path)
    now = _utc_now()
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO transactions (
                tx_id, batch_no, parent_tx_id, reg_no, sender, receiver,
                quantity, date_sent, status, reasons_json, model_a_json, model_b_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tx_id,
                normalize_text(batch_no),
                parent_tx_id,
                normalize_text(reg_no),
                normalize_text(sender),
                normalize_text(receiver),
                float(quantity),
                str(date_sent),
                status,
                json.dumps(reasons or []),
                json.dumps(model_a_check or {}),
                json.dumps(model_b_check or {}),
                now,
            ),
        )
        conn.commit()
    return get_transaction_by_id(tx_id, db_path=db_path)  # type: ignore[return-value]


def get_transaction_history(reg_no: str, only_genuine: bool = True, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return transactions in Fabric-style {Key, Record} format for Module B."""
    initialize_store(db_path)
    norm_reg = normalize_text(reg_no)
    with _connect(db_path) as conn:
        if only_genuine:
            rows = conn.execute(
                "SELECT * FROM transactions WHERE reg_no = ? AND status = 'Genuine' ORDER BY date_sent ASC",
                (norm_reg,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM transactions WHERE reg_no = ? ORDER BY date_sent ASC",
                (norm_reg,),
            ).fetchall()

    return [
        {
            "Key": r["tx_id"],
            "Record": {
                "docType": "transaction",
                "txId": r["tx_id"],
                "batchNo": r["batch_no"],
                "parentTxId": r["parent_tx_id"],
                "regNo": r["reg_no"],
                "sender": r["sender"],
                "receiver": r["receiver"],
                "quantity": r["quantity"],
                "dateSent": r["date_sent"],
                "status": r["status"],
                "receiptConfirmed": bool(r["receipt_confirmed"]),
            },
        }
        for r in rows
    ]


def get_transaction_by_id(tx_id: str, db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM transactions WHERE tx_id = ?", (tx_id.strip(),)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["reasons"] = json.loads(item.pop("reasons_json", "[]") or "[]")
    item["model_a_check"] = json.loads(item.pop("model_a_json", "{}") or "{}")
    item["model_b_check"] = json.loads(item.pop("model_b_json", "{}") or "{}")
    return item


def get_incoming_shipments(receiver_org: str, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM transactions
            WHERE receiver = ? AND status = 'Genuine'
            ORDER BY date_sent DESC, created_at DESC
            """,
            (normalize_text(receiver_org),),
        ).fetchall()
    return [dict(r) for r in rows]


def get_outgoing_shipments(sender_org: str, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM transactions
            WHERE sender = ?
            ORDER BY created_at DESC
            """,
            (normalize_text(sender_org),),
        ).fetchall()
    results = []
    for r in rows:
        item = dict(r)
        item["reasons"] = json.loads(item.pop("reasons_json", "[]") or "[]")
        results.append(item)
    return results


def confirm_shipment_receipt(tx_id: str, confirmed_by: str, db_path: Path = DEFAULT_DB_PATH) -> bool:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE transactions
            SET receipt_confirmed = 1, confirmed_by = ?, confirmed_at = ?
            WHERE tx_id = ? AND status = 'Genuine'
            """,
            (normalize_text(confirmed_by), _utc_now(), tx_id.strip()),
        )
        conn.commit()
        return cur.rowcount > 0


def get_batch_provenance(batch_no: str, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return the chronological chain of custody for a batch."""
    initialize_store(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM transactions
            WHERE batch_no = ? AND status = 'Genuine'
            ORDER BY date_sent ASC, created_at ASC
            """,
            (normalize_text(batch_no),),
        ).fetchall()
    return [dict(r) for r in rows]


def get_recent_transactions(
    limit: int = 20,
    status_filter: str | None = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        if status_filter:
            rows = conn.execute(
                "SELECT * FROM transactions WHERE status = ? ORDER BY date_sent DESC, created_at DESC LIMIT ?",
                (status_filter, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM transactions ORDER BY date_sent DESC, created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    results = []
    for r in rows:
        item = dict(r)
        item["reasons"] = json.loads(item.pop("reasons_json", "[]") or "[]")
        results.append(item)
    return results
