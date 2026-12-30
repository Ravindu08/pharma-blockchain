# PharmaChain AI — Full System Implementation & Setup Log

> මෙම ගොනුව මඟින් ව්‍යාපෘතිය සම්පූර්ණ පරිශීලක පද්ධතියක් (Full Role-Based System) බවට පත් කිරීමේ සැලැස්ම, සිදුකරන සියලු වෙනස්කම්, සහ පියවර දින වකවානු සහිතව සටහන් කරනු ලැබේ.

---

## 📅 2026-12-24 — Phase 0: System Architecture & Implementation Plan

### 1. අරමුණ (Objective)
දැනට පවතින Single-Page Research Prototype එක, සැබෑ ලෝකයේ ඖෂධ සැපයුම් දාමයක මෙන් ප්‍රධාන පරිශීලකයින් 3 දෙනෙකුට (Roles) Login වී දත්ත ඇතුළත් කිරීමට, පරීක්ෂා කිරීමට සහ සත්‍යාපනය කිරීමට හැකි **සම්පූර්ණ Role-Based System** එකක් බවට පත් කිරීම.

### 2. පරිශීලක භූමිකාවන් සහ බහු-පියවර සැපයුම් දාමය (Multi-Hop Sri Lankan Supply Chain Model)

ශ්‍රී ලංකාවේ සැබෑ ඖෂධ සැපයුම් දාමය පුද්ගලයින් 3 දෙනෙකුට පමණක් සීමා නොවේ (උදා: Public Sector හි **Manufacturer/Importer ➔ SPC ➔ MSD ➔ Hospital/Osusala** සහ Private Sector හි **Importer ➔ Main Distributor ➔ Sub-Distributors ➔ Pharmacy**).

මෙය සරලව හා ශක්තිමත්ව හැසිරවීමට **Role (අවසර මට්ටම)** සහ **Organization / Node (ආයතනය)** වෙන් කර **Multi-Hop Chain of Custody** ආකෘතිය භාවිතා කරනු ලැබේ:

| Role (පද්ධති භූමිකාව) | ඇතුළත් වන ආයතන (Organizations / Nodes) | කළ හැකි දේවල් (Capabilities) |
| :--- | :--- | :--- |
| **1. Regulator (`NMRA`)** | NMRA Sri Lanka | • නව ඖෂධ Registry එකට Add කිරීම (`AddDrugToRegistry`)<br>• බලයලත් ආයතන (SPC, MSD, Distributors, Pharmacies) ලියාපදිංචි කිරීම<br>• සියලුම Flagged ගනුදෙනු සහ XAI Fraud Alerts නිරීක්ෂණය |
| **2. Manufacturer / Importer (`PRODUCER`)** | නිෂ්පාදකයින්, ආනයනකරුවන්, **SPC (Import)** | • නව ඖෂධ Batch එකක් ආරම්භ කිරීම (`batchNo`, `produced_quantity`, `production_date`)<br>• පළමු තොගය MSD හෝ Main Distributor වෙත යැවීම |
| **3. Intermediary / Distributor (`DISTRIBUTOR`)** | **SPC**, **MSD**, Regional MSD, Main Distributors, Sub-Distributors | • **Receive & Verify:** තමන්ට ලැබුණු තොගය Genuine දැයි පරීක්ෂා කර භාරගැනීම<br>• **Forward / Re-Distribute:** තමන් භාරගත් තොගයෙන් කොටසක් හෝ සම්පූර්ණ ප්‍රමාණය ඊළඟ Distributor / MSD / Pharmacy වෙත යැවීම<br>• **Batch Conservation Check:** තමන්ට ලැබුණු ප්‍රමාණයට වඩා වැඩි ප්‍රමාණයක් ඊළඟ පියවරට යැවීම (Overselling) AI + Domain Gate මඟින් වැළැක්වීම |
| **4. Dispenser (`PHARMACIST`)** | රෝහල් (Hospitals), ඔසුසල (Osusala), පුද්ගලික ෆාමසි | • ලැබෙන ඖෂධ තොග (`txId` / `batchNo` / `regNo`) Verify කිරීම<br>• මුල් නිෂ්පාදකයාගේ සිට තමන් දක්වා ආ සම්පූර්ණ ගමන් මඟ (**Full Multi-Hop Traceability Tree**) බැලීම<br>• තොගය භාරගත් බව (Confirm Receipt) සටහන් කිරීම |

#### Multi-Hop Flow උදාහරණය:
```text
[Manufacturer / Importer] ──(10,000 units)──▶ [SPC / Main Distributor]
                                                       │
               ┌───────────────────────────────────────┴───────────────────────────────────────┐
               ▼ (6,000 units)                                                                 ▼ (4,000 units)
             [MSD]                                                                    [Sub-Distributor B]
               │                                                                               │
               ▼ (2,000 units)                                                                 ▼ (1,500 units)
      [Gov. Hospital / Osusala]                                                       [Private Pharmacy]
```
* සෑම පියවරකදීම (`Hop`) `process_transaction` (Module A + Registry + Module B + Batch Balance Check) ක්‍රියාත්මක වේ.
* යම් අතරමැදි Distributor කෙනෙක් තමන්ට ලැබුණු `6,000` ට වඩා `8,000` ක් යැවීමට උත්සාහ කළහොත් **Multi-Hop Overselling Gate** මඟින් එය ස්වයංක්‍රීයව Flag කර Blockchain එකට ලිවීම වළක්වයි.

### 3. තාක්ෂණික සැකැස්ම (Technical Design)

1. **Authentication & Session Management (`dashboard/auth.py`):**
   - Username / Password (hashed) සහ Role (`NMRA`, `DISTRIBUTOR`, `PHARMACIST`) මත පදනම් වූ Login පද්ධතිය.
   - Viva / Demo ඉදිරිපත් කිරීමේ පහසුව සඳහා Quick-Login Demo Accounts පහසුකම.
2. **Persistent Ledger & Database Layer (`integration/pipeline/ledger_store.py`):**
   - දැනට `MOCK_REGISTRY_RECORDS` සහ `MOCK_TRANSACTION_HISTORY` code එක තුළ hardcoded කර ඇති නිසා නව දත්ත save නොවේ.
   - එය විසඳීමට SQLite Database (`pharma_ledger.db`) එකක් හරහා **Local Persistent Mode** එකක් නිර්මාණය කිරීම (NMRA CSV දත්ත හා මූලික ගනුදෙනු ස්වයංක්‍රීයව seed වේ).
   - Live Hyperledger Fabric API Bridge (`localhost:3000`) ක්‍රියාත්මක විට එය හරහාද, Offline විට SQLite Ledger එක හරහාද බාධාවකින් තොරව ක්‍රියාත්මක වේ.
3. **Pre-Commit AI Pipeline (`integration/pipeline/process_transaction.py`):**
   - NMRA විසින් අලුතින් add කරන ඖෂධ සහ Distributor විසින් add කරන Genuine ගනුදෙනු Persistent Store එකේ සටහන් වන ලෙස යාවත්කාලීන කිරීම.
   - Module B Z-Score ගණනය කිරීමේදී සැබෑ ඉතිහාසය (Dynamic History) භාවිතා කිරීම.
4. **Role-Based Dashboard UI (`dashboard/app.py`):**
   - Login Screen -> Role-specific Navigation & Portals (NMRA Portal, Distributor Portal, Pharmacist Portal).
   - සියලුම XAI (Explainable AI) Root-Cause විශ්ලේෂණ සහ Ledger Explorer පහසුකම් රඳවා ගැනීම.

### 4. ක්‍රියාත්මක කිරීමේ පියවර (Implementation Roadmap)
- [x] **Step 0 (2026-12-24):** සැලැස්ම සකස් කිරීම, `setup.md` සහ වෙනම [PROJECT_PLAN.md](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/PROJECT_PLAN.md) ගොනුව නිර්මාණය කිරීම.
- [x] **Step 1 (2026-12-24):** Persistent Storage ([ledger_store.py](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/pharma-blockchain-project/integration/pipeline/ledger_store.py)) සහ User Authentication ([auth.py](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/pharma-blockchain-project/dashboard/auth.py)) නිර්මාණය (NMRA drugs 6,647, Demo Organizations 9, Demo Users 7 seed කරන ලදී).
- [x] **Step 2 (2026-12-24):** [process_transaction.py](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/pharma-blockchain-project/integration/pipeline/process_transaction.py) Pipeline එක Multi-Hop Batch Balance Check සහ Persistent Storage සමඟ සම්බන්ධ කිරීම.
- [x] **Step 3 (2026-12-24):** Role-Based Dashboard ([app.py](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/pharma-blockchain-project/dashboard/app.py)) — Login/Register, NMRA, Producer, Distributor (SPC/MSD/Sub-Distributors), Pharmacist Portals නිර්මාණය.
- [x] **Step 4 (2026-12-24):** End-to-End Testing (5/5 scenarios passed) සහ Multi-Hop Flow + Overselling Gate Verify කිරීම.

---

## 📅 2026-12-24 — Step 1–4 Implementation Log

### නිර්මාණය කළ සහ යාවත්කාලීන කළ ගොනු:
1. **`integration/pipeline/ledger_store.py` (New):** SQLite (`pharma_ledger.db`) මඟින් Drugs, Organizations, Users, Batches, සහ Multi-Hop Transactions ස්ථිරව ගබඩා කරයි. `get_org_batch_balance()` මඟින් එක් එක් ආයතනය සතු ඉතිරි තොග ප්‍රමාණය ගණනය කරයි.
2. **`dashboard/auth.py` (New):** PBKDF2-HMAC-SHA256 Password Hashing සහ Role-Based Login / Registration (`NMRA`, `PRODUCER`, `DISTRIBUTOR`, `PHARMACIST`).
3. **`integration/pipeline/process_transaction.py` (Updated):**
   - `use_mock_data=True` විට `ledger_store` හරහා සැබෑ Dynamic Registry සහ Transaction History කියවීම/ලිවීම.
   - Multi-Hop Batch Balance Conservation Gate එකතු කිරීම (`available < quantity` නම් Flagged).
4. **`dashboard/app.py` (Updated):** Login Screen, Quick-Login Demo Buttons (password: `pharma123`), සහ Role 4 සඳහා වෙන වෙනම Portals.

### Verification Results (2026-12-24):
- `test_end_to_end.py`: **5/5 Passed (100%)**.
- Multi-Hop Flow Test: `Producer -> SPC` (Genuine), `SPC -> MSD` (Genuine), `SPC Overselling 200 > 50` (Flagged & Blocked).

---

## 📅 2026-12-29 — Official Research Topic & Framework vs. System Clarification

* **Official Research Topic:**  
  *"Blockchain and AI-Driven Pharmaceutical Supply Chain Framework for Secure Drug Traceability and Transaction Anomaly Detection"*

### Framework එකක් සහ System එකක් අතර සම්බන්ධය (Viva / Thesis Positioning):
* **"Framework" යන්න Topic එකේ තිබී "System" එකක් නිර්මාණය කිරීම කිසිදු ගැටලුවක් නොවේ — එය පර්යේෂණ ප්‍රමිතියයි:**
  1. **Framework (සංකල්පීය හා ගෘහනිර්මාණ ව්‍යුහය):** අප විසින් යෝජනා කරන Layers 5ක සැලැස්මයි (NMRA Regulatory Layer + Dual Isolation Forest AI Layer + Pre-Commit Validation Gate + Hyperledger Fabric Ledger Layer + Role-Based Multi-Hop Access Layer).
  2. **System / Prototype (ප්‍රායෝගික ක්‍රියාත්මක කිරීම):** අප ගොඩනැගූ Role-Based Web System එක (`PharmaChain AI`) යනු එම **Framework එක සැබෑ ලෝකයේ ක්‍රියාත්මක වන බව ඔප්පු කරන Reference Implementation / Proof-of-Concept (PoC)** එකයි.
* **Viva Defense පිළිතුර:** *"Our research proposes an architectural **Framework** combining Hyperledger Fabric, Dual Isolation Forests, and Pre-Commit Validation, and we implemented a working **Prototype System** as a Proof-of-Concept to empirically evaluate its accuracy, multi-hop traceability, and fraud prevention."*

---

## 📅 2026-12-29 — Phase 1 Approved & Phase 2 Started (`feature/fullstack-platform`)

* **Branch Created:** `main` වෙතින් `feature/fullstack-platform` branch එක නිර්මාණය කර [PROJECT_PLAN.md](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/PROJECT_PLAN.md) Full-Stack 7-Phase Architecture අනුව update කරන ලදී.
* **Phase 2 Scope:** PostgreSQL (Docker), Node.js/Express + Prisma ORM, JWT + bcrypt + RBAC (`AGENT`, `DISTRIBUTOR`, `PHARMACY`, `ADMIN`), User Management, Public Medicine Catalogue, සහ React + TypeScript + Vite + Tailwind CSS Frontend.
* **Phase 2 Implemented Files (`feature/fullstack-platform`):**
  * [docker-compose.yml](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/docker-compose.yml): PostgreSQL 16 service on port `5433` (local Windows `postgresql-x64-18` `5432` port conflict වළක්වා ගැනීමට).
  * [schema.prisma](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/prisma/schema.prisma) & [seed.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/prisma/seed.js): Full ER models (`Organization`, `User`, `Medicine`, `Transaction`, `AIAnalysis`, `Stock`, `StockMovement`, `AuditLog`) + Real NMRA CSV import + Demo accounts.
  * Backend API ([app.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/app.js), [auth.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/auth.js), [users.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/users.js), [medicines.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/medicines.js)): JWT + bcrypt + RBAC + Rate Limiting + Helmet + Audit Logs. Verified `node -e "require('./src/app')"` passed.
  * Frontend ([App.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/App.tsx), [PublicCataloguePage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/PublicCataloguePage.tsx), [LoginPage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/LoginPage.tsx), [RoleDashboardPage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/RoleDashboardPage.tsx)): `tsc -b && vite build` passed (`0` errors).
* **Phase 2 Verification (2026-12-29):**
  * Docker PostgreSQL 16 (`pharmachain_postgres` on port `5433`) started & healthy; Prisma migration `20261229133234_init` applied.
  * Seeded `4` Demo Organizations, `4` Demo Users (`DemoUser@2026`), and **`6,635` real NMRA medicines** from `nmra_clean.csv`.
  * Backend (`http://localhost:4000`) & Frontend (`http://localhost:5173`) running; API checks passed (`/api/health` -> `ok / connected`, `/api/medicines?q=PARACETAMOL` -> `69` matches, Admin JWT Login & `/api/users` -> `4` users).

* **Phase 3 Verification (2026-12-29):**
  * **Backend:** Added `POST /api/medicines/import` ([medicines.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/medicines.js)), [transactions.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/transactions.js), and [stock.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/stock.js).
  * **Frontend:** Updated [RoleDashboardPage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/RoleDashboardPage.tsx) with Transactions, Batch Stock, Receipt Confirmation, and Admin NMRA CSV/Excel Import (`tsc -b && vite build` passed with `0` errors).
  * **End-to-End API Test:** `Agent -> Distributor` (`100` units, `DISPATCHED` -> `RECEIVED`) -> `Distributor -> Pharmacy` (`40` units, `DISPATCHED` -> `RECEIVED`) -> Verified atomic stock balances (`Dist = 60`, `Pharm = 40`).

* **Phase 4 Verification (2026-12-29):**
  * **AI Service (`/ai-service`):** FastAPI service (`http://localhost:8000`) with Isolation Forest + Autoencoder (`sklearn.MLPRegressor` on local Python `3.14.2`, `tensorflow.keras` in [Dockerfile](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/ai-service/Dockerfile) for Python 3.11) + [evaluate.py](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/ai-service/app/evaluate.py).
  * **Backend & Frontend Integration:** Added [aiClient.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/lib/aiClient.js), AI gating in [transactions.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/transactions.js), and Admin AI Review Queue in [RoleDashboardPage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/RoleDashboardPage.tsx) (`tsc -b && vite build` passed).

* **Phase 5 Verification & Cleanup (2026-12-29):**
  * **Cleanup:** Moved `nmra_clean.csv` & `transactions_clean.csv` to `ai-service/data/` and removed redundant `pharma-blockchain-project` files from `feature/fullstack-platform` (preserved on `main`).
  * **Hyperledger Fabric (`/blockchain`):** Created JS chaincode [pharmachainContract.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/blockchain/chaincode/pharmachainContract.js) (`node -c` passed), [setup-fabric.sh](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/blockchain/scripts/setup-fabric.sh), and Backend [fabricClient.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/lib/fabricClient.js) (`@hyperledger/fabric-gateway`).
  * **Traceability UI:** Added Blockchain Traceability tab in [RoleDashboardPage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/RoleDashboardPage.tsx) + `GET /api/transactions/traceability/:regNo`.

* **Phase 6 & 7 Verification & Git Push (2026-12-29):**
  * **CSV Reports:** Added [reports.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/src/routes/reports.js) (`/api/reports/transactions.csv`, `/api/reports/stock.csv`) and Admin CSV Reports tab in [RoleDashboardPage.tsx](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/frontend/src/pages/RoleDashboardPage.tsx).
  * **Tests & Docs:** Created [integration.test.js](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/backend/tests/integration.test.js), [README.md](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/README.md), and [docs/README.md](file:///c:/Users/Dell/Desktop/Research/Development/Research%20Real/docs/README.md).
  * **Git Branch:** Pushed full-stack platform separately to `origin feature/fullstack-platform` (`main` and `feature/real-data-retrain` untouched).

---

## 📅 2026-12-30 — Research Scope, Data Justification & Evaluation Strategy

### 1. Supply Chain Scope & Roles Clarification
* **SPC & MSD:** Approved proposal එකේ SPC/MSD සඳහන් වන නිසා supervisor සමඟ confirm කළ යුතු අතර, real data ලබාගැනීමේදී private-sector data පාවිච්චි කරමින් SPC/MSD demo Distributor organizations ලෙස system එකේ තබාගත හැක.
* **Manufacturer vs. Agent:** ඖෂධ බොහොමයක් විදේශයන්හි නිෂ්පාදනය කර local **Agent** හරහා ආනයනය කරන බැවින් Manufacturer login නොමැතිව Agent විසින් batch details register කිරීම සැබෑ ලෝකයට ගැළපේ.
* **Batch Re-approval & Outgoing Stock:** එකම batch එකක් නැවත shipment වලදී regulator විසින් නැවත approve කිරීම අවශ්‍ය නොවේ (recall නොවූ බව සහ ඉතිරි quantity පරීක්ෂාව පමණි). Pharmacy stock යථාර්ථවාදීව පවත්වා ගැනීමට **Dispense / Write-off (Sold, Damaged, Expired)** සහ **Inter-Pharmacy Transfer (AI Flagging)** future enhancement ලෙස සැලසුම් කර ඇත.
* **NMRA Agent Mismatch:** NMRA dataset එකේ සඳහන් agent නමට වඩා වෙනස් agent කෙනෙක් batch register කරන්නේ නම් hard-block නොකර **Warning / Reviewer Queue** වෙත යොමු කිරීම වඩාත් ප්‍රායෝගිකයි.

### 2. Data & AI Anomaly Evaluation Strategy
* **NMRA Dataset:** දැනට ඇති 2026 NMRA dataset එක (`6,653` valid registrations) සම්පූර්ණයෙන්ම ප්‍රමාණවත් වේ.
* **Upstream (`Agent → Distributor`) Data:** Commercial confidentiality නිසා Agent → Distributor real invoices නොමැති වුවද, **Distributor/Supplier → Pharmacy real invoices** (`260` rows / `217` verified medicine rows + 3–6 month POS export when available) මඟින් AI Anomaly Detection (Quantity, Price, Timing Gap, Expiry) 100% train කළ හැක. Agent → Distributor hop එක controlled synthetic/demo scenarios මඟින් verify කෙරේ.
* **Unsupervised Training & Controlled Anomaly Injection:** Real pharmacy records තුළ confirmed fraud labels නොමැති වීම සාමාන්‍ය තත්ත්වයකි. Isolation Forest + Autoencoder models **unsupervised** ලෙස normal baseline මත train කර, evaluation (Precision, Recall, F1-score, FPR) සඳහා **Controlled Anomaly Injection** (Quantity spikes, Price anomalies, Rapid duplicate dispatches, Short-expiry batches) භාවිතා කරන බව thesis එකේ පැහැදිලිව සඳහන් කෙරේ.

---
*(සටහන: ඉදිරි සෑම පියවරක්ම සම්පූර්ණ කළ පසු දිනය සහ විස්තර මෙම ගොනුවට එකතු කරනු ලැබේ.)*
