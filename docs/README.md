# API & Evaluation Documentation

## Core Backend REST Endpoints
- `GET /api/health` — Database connectivity check
- `GET /api/medicines` — Public NMRA medicine search & filtering (`q`, `manufacturer`, `country`, `page`, `limit`)
- `GET /api/medicines/:regNo` — Public medicine registration details
- `POST /api/medicines/import` — *(ADMIN)* Import NMRA CSV/XLS/XLSX file
- `POST /api/auth/login` — JWT authentication
- `GET /api/auth/me` — Current user session
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/:id` — *(ADMIN)* User & role management
- `GET /api/transactions`, `POST /api/transactions` — Supply chain dispatch (`AGENT` → `DISTRIBUTOR` → `PHARMACY`)
- `POST /api/transactions/:id/confirm-receipt` — Receiver confirmation & atomic batch stock update
- `POST /api/transactions/:id/review` — *(ADMIN)* Human review (`APPROVE` / `REJECT`) for AI-flagged transactions
- `GET /api/transactions/traceability/:regNo` — Off-chain + Hyperledger Fabric traceability query
- `GET /api/stock` — Batch-level stock balances
- `GET /api/reports/transactions.csv`, `GET /api/reports/stock.csv` — *(ADMIN)* CSV exports

## AI Service Endpoints (`http://localhost:8000`)
- `GET /health` — Model readiness & autoencoder backend
- `POST /analyze` — Isolation Forest + Autoencoder scoring with configurable threshold
- `POST /retrain` — Retrain models on current baseline dataset
