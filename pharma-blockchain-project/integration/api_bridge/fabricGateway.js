"use strict";

/**
 * Fabric connection helper for the API bridge.
 *
 * This file keeps the tricky Fabric setup in one place:
 * - the connection profile tells the SDK which peers/orderers to use
 * - the wallet stores the application identity certificate and private key
 * - the channel name selects the ledger the app will talk to
 * - the chaincode name selects which smart contract to invoke
 */

const fs = require("fs");
const path = require("path");
const { Gateway, Wallets } = require("fabric-network");

let cachedGateway;
let cachedContracts;

function resolveProjectPath(relativePath) {
  return path.resolve(__dirname, "..", "..", relativePath);
}

function loadJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

async function connectToFabric() {
  if (cachedGateway && cachedContracts) {
    return cachedContracts;
  }

  const connectionProfilePath = process.env.FABRIC_CONNECTION_PROFILE;
  const walletPath = process.env.FABRIC_WALLET_PATH || resolveProjectPath("integration/api_bridge/wallet");
  const identityLabel = process.env.FABRIC_IDENTITY || "appUser";
  const channelName = process.env.FABRIC_CHANNEL_NAME || "mychannel";
  const registryChaincodeName = process.env.FABRIC_REGISTRY_CHAINCODE || "registry";
  const transactionChaincodeName = process.env.FABRIC_TRANSACTION_CHAINCODE || "transaction";

  if (!connectionProfilePath) {
    throw new Error(
      "FABRIC_CONNECTION_PROFILE is required. Point it to a test-network connection profile, for example connection-org1.json."
    );
  }

  if (!fs.existsSync(connectionProfilePath)) {
    throw new Error(`Connection profile not found: ${connectionProfilePath}`);
  }

  const ccp = loadJson(connectionProfilePath);
  const wallet = await Wallets.newFileSystemWallet(walletPath);
  const identity = await wallet.get(identityLabel);

  if (!identity) {
    throw new Error(
      `Identity '${identityLabel}' not found in wallet at ${walletPath}. ` +
        "Enrol or import the user certificate before starting the API."
    );
  }

  // Gateway ties the wallet identity to the Fabric network connection.
  // Discovery is enabled so the SDK can locate the peers for the channel.
  const gateway = new Gateway();
  await gateway.connect(ccp, {
    wallet,
    identity: identityLabel,
    discovery: {
      enabled: true,
      asLocalhost: true,
    },
  });

  const network = await gateway.getNetwork(channelName);
  const registryContract = network.getContract(registryChaincodeName);
  const transactionContract = network.getContract(transactionChaincodeName);

  cachedGateway = gateway;
  cachedContracts = {
    registryContract,
    transactionContract,
    channelName,
    registryChaincodeName,
    transactionChaincodeName,
  };

  return cachedContracts;
}

async function closeFabricConnection() {
  if (cachedGateway) {
    await cachedGateway.disconnect();
    cachedGateway = undefined;
    cachedContracts = undefined;
  }
}

module.exports = {
  connectToFabric,
  closeFabricConnection,
};
