#!/usr/bin/env bash
set -euo pipefail

# Run inside WSL2 (Ubuntu) with Docker Desktop WSL integration enabled.
FABRIC_DIR="${HOME}/fabric-samples"

if [ ! -d "${FABRIC_DIR}" ]; then
  echo "[Setup] Downloading Hyperledger Fabric samples & binaries..."
  curl -sSLO https://raw.githubusercontent.com/hyperledger/fabric/main/scripts/install-fabric.sh
  chmod +x install-fabric.sh
  ./install-fabric.sh docker samples binary
  mv fabric-samples "${FABRIC_DIR}"
fi

cd "${FABRIC_DIR}/test-network"
./network.sh down
./network.sh up createChannel -c mychannel -ca -s couchdb

CHAINCODE_PATH="$(cd "$(dirname "$0")/../chaincode" && pwd)"
./network.sh deployCC -ccn pharmachain -ccp "${CHAINCODE_PATH}" -ccl javascript -c mychannel

echo "[Setup] Hyperledger Fabric test-network & pharmachain JS chaincode deployed on mychannel!"
