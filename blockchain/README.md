# Hyperledger Fabric Blockchain Layer

This module contains the Hyperledger Fabric JavaScript Chaincode (`PharmaChainContract`) and local `test-network` deployment script.

## Chaincode Functions
- `CreateTransaction(txId, regNo, batchNumber, quantity, senderOrg, receiverOrg, timestamp, approvalStatus)`
- `ApproveTransaction(txId, reviewerId, timestamp)`
- `RejectTransaction(txId, reviewerId, reason, timestamp)`
- `ConfirmReceipt(txId, receiverOrg, receivedQuantity, timestamp)`
- `GetTransactionById(txId)`
- `GetTransactionHistory(txId)`
- `GetMedicineTraceability(regNo, batchNumber)`

## Local Setup (WSL2 + Docker)
1. Ensure Docker Desktop is running with WSL2 integration enabled.
2. In WSL2 terminal, run:
   ```bash
   bash blockchain/scripts/setup-fabric.sh
   ```
3. Set `FABRIC_ENABLED=true` and the `FABRIC_*` identity/TLS paths in `backend/.env` to connect the Express backend to the live Fabric peer via `@hyperledger/fabric-gateway`.
