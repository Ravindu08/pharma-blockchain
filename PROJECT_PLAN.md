# 🗺️ Project Plan: AI & Blockchain-Based Pharmaceutical Supply Chain System

**Official Research Topic:**  
*"Blockchain and AI-Driven Pharmaceutical Supply Chain Framework for Secure Drug Traceability and Transaction Anomaly Detection"*

> **Branch Strategy:**
> - `main`: Original Streamlit + SQLite + Dual Isolation Forest Proof-of-Concept.
> - `feature/real-data-retrain`: NMRA 2026 + Augmented Transactions v3 experiment.
> - `feature/fullstack-platform` *(Active)*: Full-stack production-grade research platform.

---

## 1. Technology Stack
* **Frontend:** React + TypeScript + Vite + Tailwind CSS
* **Backend:** Node.js + Express.js + Prisma ORM + PostgreSQL
* **Authentication:** JWT + bcrypt + Role-Based Access Control (`AGENT`, `DISTRIBUTOR`, `PHARMACY`, `ADMIN`)
* **AI Service:** Python + FastAPI + Scikit-learn (Isolation Forest) + TensorFlow/Keras (Autoencoder)
* **Blockchain:** Hyperledger Fabric `test-network` + JavaScript Chaincode
* **Environment:** Docker & Docker Compose

---

## 2. Project Structure
```text
/frontend      -> React + TypeScript + Vite + Tailwind CSS
/backend       -> Node.js + Express + Prisma + PostgreSQL + Fabric Gateway
/ai-service    -> Python + FastAPI + Isolation Forest + Autoencoder
/blockchain    -> Hyperledger Fabric test-network + JS Chaincode
/docs          -> Architecture, API docs, Evaluation & Setup notes
docker-compose.yml
```

---

## 3. Development Phases

### Phase 1 – Planning and Architecture ✅
- [x] Inspect existing workspace & environment (Node v22, Docker v29, WSL2).
- [x] Design 5-layer system architecture, PostgreSQL ER schema, RBAC matrix, and transaction state machine (`DRAFT`, `PENDING_AI`, `PENDING_REVIEW`, `APPROVED`, `DISPATCHED`, `RECEIVED`, `REJECTED`).
- [x] Align AI & Hyperledger Fabric integration boundaries.

### Phase 2 – Frontend and Backend Foundation ✅
- [x] PostgreSQL via Docker Compose (`5433`) + Prisma schema & initial migration (`20261229133234_init`).
- [x] Node/Express API with JWT + bcrypt auth, RBAC, rate limiting, CORS, and audit logs.
- [x] Four role-based dashboards (`AGENT`, `DISTRIBUTOR`, `PHARMACY`, `ADMIN`).
- [x] Admin User Management (create, update, deactivate, assign roles).
- [x] Public Medicine Catalogue (accessible without login, search & filter across 6,635 real NMRA records).

### Phase 3 – Medicine and Transaction Management ✅
- [x] NMRA CSV/Excel import pipeline (`POST /api/medicines/import`) using `multer` + `xlsx`.
- [x] Agent → Distributor and Distributor → Pharmacy transaction workflows (`transactions.js`).
- [x] Receipt confirmation, discrepancy reporting, and atomic batch-level stock management (`stock.js`).

### Phase 4 – AI Integration ✅
- [x] Python FastAPI service (`/ai-service`) with Isolation Forest + Autoencoder (`tensorflow.keras` in Docker / `MLPRegressor` on local Python 3.14).
- [x] Configurable anomaly threshold, feature explanations, and Admin human review workflow (`POST /api/transactions/:id/review`).
- [x] Precision, Recall, F1-score, FPR evaluation pipeline (`ai-service/app/evaluate.py`).

### Phase 5 – Blockchain Integration ✅
- [x] Hyperledger Fabric JS Chaincode (`/blockchain/chaincode/pharmachainContract.js`) with `CreateTransaction`, `ApproveTransaction`, `RejectTransaction`, `ConfirmReceipt`, `GetTransactionById`, `GetTransactionHistory`, `GetMedicineTraceability`.
- [x] WSL2 `test-network` deployment script (`blockchain/scripts/setup-fabric.sh`) & Backend Fabric Gateway client (`backend/src/lib/fabricClient.js`).
- [x] Frontend Blockchain Traceability lookup & on-chain status indicator.

### Phase 6 – Testing and Evaluation ✅
- [x] Integration & security RBAC testing (`backend/tests/integration.test.js`), AI evaluation (`ai-service/app/evaluate.py`), and CSV report exports (`backend/src/routes/reports.js`).

### Phase 7 – Finalization ✅
- [x] Complete documentation (`README.md`, `docs/README.md`, `blockchain/README.md`), demo seed scripts, and pushed to `feature/fullstack-platform`.
