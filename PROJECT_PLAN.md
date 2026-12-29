# PharmaChain AI — Full System Project Plan & Architecture

**Created:** 2026-12-24  
**Project:** AI-Enhanced Blockchain Pharmaceutical Traceability & Anti-Counterfeiting System (Sri Lanka NMRA Multi-Hop Supply Chain)

---

## 1. Project Structure (ව්‍යාපෘති ව්‍යුහය)

පවතින AI + Blockchain prototype එක සම්පූර්ණ Multi-Role, Multi-Hop පද්ධතියක් බවට පත් කිරීම සඳහා යාවත්කාලීන කළ ව්‍යාපෘති ව්‍යුහය පහත පරිදි වේ:

```text
Research Real/
├── RESEARCH_NOTES.md                        # පර්යේෂණ සටහන් සහ Viva කරුණු
├── PROJECT_PLAN.md                          # සම්පූර්ණ පද්ධති සැලැස්ම සහ ව්‍යුහය (මෙම ගොනුව)
├── setup.md                                 # දින වකවානු සහිතව සිදුකරන සියලු වෙනස්කම් සටහන
│
└── pharma-blockchain-project/
    ├── ai/                                  # AI / ML Anomaly Detection Layer
    │   ├── data/
    │   │   ├── nmra_clean.csv               # ශ්‍රී ලංකා NMRA නිල ඖෂධ දත්ත (6,661 records)
    │   │   └── transactions_clean.csv       # ගනුදෙනු පුහුණු දත්ත (5,000 records)
    │   ├── model_a_registry/
    │   │   └── train_model.py               # Module A: NMRA Paperwork Verification (Isolation Forest)
    │   └── model_b_transactions/
    │       └── train_model.py               # Module B: Movement Anomaly Detection (Isolation Forest)
    │
    ├── blockchain/                          # Hyperledger Fabric Smart Contracts
    │   └── chaincode/
    │       ├── registryContract.js          # On-chain Drug Registry
    │       └── transactionContract.js       # On-chain Immutable Transaction Ledger
    │
    ├── integration/                         # Backend Pipeline & Persistence Layer
    │   ├── api_bridge/
    │   │   ├── server.js                    # Express.js Fabric Gateway API
    │   │   └── fabricGateway.js
    │   └── pipeline/
    │       ├── ledger_store.py              # [NEW] SQLite Persistent Ledger & Multi-Hop Store
    │       └── process_transaction.py       # [UPDATED] Pre-Commit AI + Multi-Hop Gate Engine
    │
    ├── dashboard/                           # Frontend & Authentication Layer (Streamlit)
    │   ├── auth.py                          # [NEW] User Login, Registration & Role/Org Management
    │   └── app.py                           # [UPDATED] Role-Based Multi-Portal Dashboard
    │
    └── tests/
        └── test_end_to_end.py               # [UPDATED] Multi-Hop & Role-Based End-to-End Tests
```

---

## 2. Multi-Hop Supply Chain & Role Architecture

ශ්‍රී ලංකාවේ රාජ්‍ය (Public) සහ පුද්ගලික (Private) ඖෂධ සැපයුම් දාම දෙකම ආවරණය වන පරිදි **Role (අවසර මට්ටම)** සහ **Organization (ආයතනය)** වෙන් කර ඇත:

```text
[Manufacturer / Importer] ──▶ [SPC / Main Distributor] ──▶ [MSD / Sub-Distributor] ──▶ [Hospital / Pharmacy]
```

### පරිශීලක භූමිකාවන් 4 (System Roles):

1. **`NMRA` (Regulator / Admin)**
   - *ආයතන උදාහරණ:* National Medicines Regulatory Authority (NMRA)
   - *බලතල:*
     - නව ඖෂධ NMRA Registry එකට ඇතුළත් කිරීම.
     - බලයලත් ආයතන (SPC, MSD, Distributors, Pharmacies) ලියාපදිංචි කිරීම / අනුමත කිරීම.
     - සියලුම Flagged (ව්‍යාජ/සැකකටයුතු) ගනුදෙනු සහ XAI Root Causes නිරීක්ෂණය.

2. **`PRODUCER` (Manufacturer / Importer)**
   - *ආයතන උදාහරණ:* Concept Pharmaceuticals, Apex Pharma, SPC (Import Division)
   - *බලතල:*
     - නව ඖෂධ Batch එකක් නිර්මාණය කිරීම (`batchNo`, `produced_quantity`, `production_date`).
     - පළමු තොගය SPC, MSD හෝ Main Distributor වෙත නිකුත් කිරීම (Pre-Commit AI Gate හරහා).

3. **`DISTRIBUTOR` (SPC / MSD / Main & Sub-Distributors)**
   - *ආයතන උදාහරණ:* State Pharmaceuticals Corporation (SPC), Medical Supplies Division (MSD), Sofcare International, Regional MSDs, Sub-Distributors
   - *බලතල:*
     - **Incoming Stock:** තමන් වෙත එවන ලද තොග පරීක්ෂා කර **Accept / Confirm Receipt** කිරීම.
     - **Forward Dispatch:** තමන් සතු තොගයෙන් කොටසක් හෝ සම්පූර්ණ ප්‍රමාණය ඊළඟ ආයතනයට (MSD / Sub-Distributor / Hospital / Pharmacy) යැවීම.
     - **Batch Balance Protection:** තමන්ට ලැබුණු ප්‍රමාණය ඉක්මවා යැවීමට උත්සාහ කළහොත් (`outgoing > remaining_balance`) **Multi-Hop Overselling Gate** මඟින් ස්වයංක්‍රීයව Flag වේ.

4. **`PHARMACIST` (Retail Pharmacy / Hospital / Osusala)**
   - *ආයතන උදාහරණ:* Osusala Pharmacy, National Hospital Colombo, City Pharmacy
   - *බලතල:*
     - **Verify Stock:** `txId`, `batchNo`, හෝ `regNo` මඟින් ඖෂධයේ සත්‍යතාව පරීක්ෂා කිරීම.
     - **Provenance Tree:** මුල් නිෂ්පාදකයාගේ සිට SPC/MSD/Distributors හරහා තමන් දක්වා ආ සම්පූර්ණ ගමන් මඟ බැලීම.
     - **Confirm Receipt:** තොගය නිවැරදිව භාරගත් බව Ledger එකේ සටහන් කිරීම.

---

## 3. Database Schema (`pharma_ledger.db` - SQLite)

Offline / Standalone මට්ටමේදී දත්ත ස්ථිරව ගබඩා කිරීමට පහත Tables භාවිතා වේ (Live Hyperledger Fabric සම්බන්ධ වූ විට Fabric API Bridge සමඟ Sync වේ):

1. **`organizations`**: `org_id`, `org_name`, `org_type` (`NMRA`, `PRODUCER`, `DISTRIBUTOR`, `PHARMACIST`), `license_no`, `status`
2. **`users`**: `user_id`, `username`, `password_hash`, `full_name`, `role`, `org_id`, `created_at`
3. **`drugs` (NMRA Registry)**: `reg_no` (PK), `brand`, `manufacturer`, `country`, `validation`, `registered_by`, `created_at`
4. **`batches`**: `batch_no` (PK), `reg_no`, `producer_org`, `produced_quantity`, `production_date`, `created_at`
5. **`transactions`**: `tx_id` (PK), `batch_no`, `parent_tx_id`, `reg_no`, `sender_org`, `receiver_org`, `quantity`, `date_sent`, `status` (`Genuine` / `Flagged`), `receipt_confirmed` (`0`/`1`), `confirmed_by`, `confirmed_at`, `reasons_json`, `model_a_json`, `model_b_json`, `created_at`

---

## 4. Step-by-Step Build Roadmap (පියවරෙන් පියවර සැලැස්ම)

- **Step 1 — Authentication & Persistent Ledger Layer (`auth.py` & `ledger_store.py`)**
  - SQLite schema නිර්මාණය සහ `nmra_clean.csv` (මූලික records) + Demo Organizations/Users (NMRA, Producer, SPC, MSD, Sub-Distributor, Pharmacy) seed කිරීම.
  - Password hashing (SHA-256 + salt) සහ Login/Signup functions සෑදීම.
- **Step 2 — Pre-Commit AI & Multi-Hop Pipeline (`process_transaction.py`)**
  - Batch Balance / Multi-Hop Conservation rule එක එකතු කිරීම (`Available Balance >= Requested Quantity`).
  - `Genuine` සහ `Flagged` ගනුදෙනු (audit trail සඳහා) සහ NMRA විසින් add කරන නව ඖෂධ Persistent Store එකේ save වන ලෙස යාවත්කාලීන කිරීම.
- **Step 3 — Role-Based Dashboard (`dashboard/app.py`)**
  - **Login Page:** Clean UI + Demo Quick-Login buttons (NMRA, Manufacturer, SPC, MSD, Sub-Distributor, Pharmacist).
  - **NMRA Portal:** Add Drug, Search Registry (6,661+ drugs), Manage Organizations, Fraud Audit Dashboard.
  - **Producer Portal:** Create Batch & Initial Dispatch.
  - **Distributor Portal (SPC / MSD / Sub-Distributors):** Incoming Shipments (Accept) + Forward Dispatch (with real-time available balance & AI Gate).
  - **Pharmacist Portal:** Verify by `txId`/`batchNo`/`regNo`, Full Multi-Hop Provenance Chain, Confirm Receipt.
- **Step 4 — End-to-End Testing & Verification**
  - Multi-hop flow test (Producer -> SPC -> MSD -> Hospital) + Multi-hop overselling block test + `test_end_to_end.py` සියලුම cases pass වීම තහවුරු කිරීම.
