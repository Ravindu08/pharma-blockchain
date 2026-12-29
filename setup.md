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

## 📅 2026-12-29 — Git Backup & Real Dataset Retraining (`feature/real-data-retrain`)

* **Git Repository Setup:**
  * Root `.gitignore` නිර්මාණය කර original working system එක `main` branch එකට commit (`92ba864`) කර `https://github.com/Ravindu08/pharma-blockchain.git` වෙත push කරන ලදී.
  * අලුත් datasets සඳහා වෙනම **`feature/real-data-retrain`** branch එක නිර්මාණය කරන ලදී (ඉදිරියේදී මාස 6ක dataset ලැබුණු විට `main` වෙතින් වෙනම branch එකක් සාදා compare කළ හැක).
* **Dataset Preparation (`ai/scripts/prepare_v3_datasets.py`):**
  * **NMRA 2026 (`MEDICINE_VALID_REGISTRATIONS_16.12.2026.xls`):** `6,653` valid records clean කර `nmra_clean.csv` වෙත save කරන ලදී.
  * **Transactions v3 (`Pharma_Supply_Chain_Transactions_Dataset_v3.xlsx`):** `260` rows අතුරින් `Verified` human-medicine rows **`217`** ක් filter කර (`Needs_Review`, veterinary `Stock_Records`, returns, සහ non-medicine items ඉවත් කර), `133/217` ක් NMRA 2026 සමඟ match කරන ලදී.
  * **Statistical Data Augmentation:** එම සැබෑ Sri Lankan pharmacy records 217 පදනම් කරගෙන **`5,000`** rows (`transactions_raw.csv`, `transactions_clean.csv`) නිර්මාණය කරන ලදී (`Quantity` min `1`, median `2`, mean `4.90`, max `62`).
* **Model Retraining & Verification:**
  * **Module A (`model_a_registry/train_model.py`):** `6,653` records මත retrain කරන ලදී (Flagged: `333`, Anomaly rate: `5.01%`).
  * **Module B (`model_b_transactions/train_model.py`):** `5,000` augmented records මත retrain කරන ලදී (Flagged: `250`, Anomaly rate: `5.00%`).
  * **Verification (`test_end_to_end.py`):** `5/5 scenarios passed`.

---
*(සටහන: ඉදිරි සෑම පියවරක්ම සම්පූර්ණ කළ පසු දිනය සහ විස්තර මෙම ගොනුවට එකතු කරනු ලැබේ.)*
