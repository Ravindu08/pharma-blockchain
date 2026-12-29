# PharmaChain AI — Full-Stack Research Platform

**Title:** *Blockchain and AI-Driven Pharmaceutical Supply Chain Framework for Secure Drug Traceability and Transaction Anomaly Detection*

## Architecture
- **Frontend (`/frontend`):** React + TypeScript + Vite + Tailwind CSS (`http://localhost:5173`)
- **Backend (`/backend`):** Node.js + Express + Prisma + PostgreSQL (`http://localhost:4000`)
- **AI Service (`/ai-service`):** Python + FastAPI + Isolation Forest + Autoencoder (`http://localhost:8000`)
- **Blockchain (`/blockchain`):** Hyperledger Fabric `test-network` + JavaScript Chaincode (`PharmaChainContract`)

## Local Run Instructions
1. **Start PostgreSQL (Docker):**
   ```bash
   docker compose up -d postgres --wait
   ```
2. **Backend Setup & Seed:**
   ```bash
   cd backend
   cp .env.example .env
   npm install
   npx prisma migrate dev --name init
   npm run prisma:seed
   node src/server.js
   ```
3. **AI Service:**
   ```bash
   cd ai-service
   uvicorn app.main:app --port 8000
   ```
   *(For TensorFlow/Keras on Python 3.11, build and run `ai-service/Dockerfile`.)*
4. **Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
5. **Hyperledger Fabric (WSL2 + Docker):**
   ```bash
   bash blockchain/scripts/setup-fabric.sh
   ```

## Demo Accounts (Password: `DemoUser@2026`)
- Admin: `admin@pharmachain.local`
- Agent: `agent@pharmachain.local`
- Distributor: `distributor@pharmachain.local`
- Pharmacy: `pharmacy@pharmachain.local`
