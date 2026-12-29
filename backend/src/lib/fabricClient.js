const fs = require("fs");
const crypto = require("crypto");
const grpc = require("@grpc/grpc-js");
const { connect, signers } = require("@hyperledger/fabric-gateway");

function isFabricEnabled() {
  return String(process.env.FABRIC_ENABLED || "false").toLowerCase() === "true";
}

async function withContract(fn) {
  if (!isFabricEnabled()) {
    return { submitted: false, reason: "FABRIC_ENABLED is not set to true." };
  }

  const certPath = process.env.FABRIC_CERT_PATH;
  const keyPath = process.env.FABRIC_KEY_PATH;
  const tlsCertPath = process.env.FABRIC_TLS_CERT_PATH;
  const peerEndpoint = process.env.FABRIC_PEER_ENDPOINT || "localhost:7051";
  const peerHostAlias = process.env.FABRIC_PEER_HOST_ALIAS || "peer0.org1.example.com";
  const mspId = process.env.FABRIC_MSP_ID || "Org1MSP";
  const channelName = process.env.FABRIC_CHANNEL_NAME || "mychannel";
  const chaincodeName = process.env.FABRIC_CHAINCODE_NAME || "pharmachain";

  if (!certPath || !keyPath || !tlsCertPath) {
    return { submitted: false, reason: "Fabric credential paths are not configured in backend/.env." };
  }

  let client;
  let gateway;
  try {
    const tlsRootCert = fs.readFileSync(tlsCertPath);
    const credentials = grpc.credentials.createSsl(tlsRootCert);
    client = new grpc.Client(peerEndpoint, credentials, {
      "grpc.ssl_target_name_override": peerHostAlias,
    });

    const cert = fs.readFileSync(certPath);
    const privateKeyPem = fs.readFileSync(keyPath);
    const privateKey = crypto.createPrivateKey(privateKeyPem);

    gateway = connect({
      client,
      identity: { mspId, credentials: cert },
      signer: signers.newPrivateKeySigner(privateKey),
    });

    const network = gateway.getNetwork(channelName);
    const contract = network.getContract(chaincodeName);
    const data = await fn(contract);
    return { submitted: true, data };
  } catch (err) {
    return { submitted: false, reason: err.message };
  } finally {
    if (gateway) gateway.close();
    if (client) client.close();
  }
}

async function submitCreateTransaction(txRecord) {
  return withContract(async (contract) => {
    const commit = await contract.submitAsync(
      "CreateTransaction",
      {
        arguments: [
          txRecord.txCode,
          txRecord.regNo,
          txRecord.batchNumber,
          String(txRecord.quantity),
          txRecord.senderOrg?.name || txRecord.senderOrgId,
          txRecord.receiverOrgIdRel?.name || txRecord.receiverOrgId,
          new Date(txRecord.transactionDate).toISOString(),
          "APPROVED",
        ],
      }
    );
    const status = await commit.getStatus();
    return { fabricTxId: commit.getTransactionId(), commitStatus: status.code };
  });
}

async function submitConfirmReceipt(txRecord, receivedQty) {
  return withContract(async (contract) => {
    const res = await contract.submitTransaction(
      "ConfirmReceipt",
      txRecord.txCode,
      txRecord.receiverOrgIdRel?.name || txRecord.receiverOrgId,
      String(receivedQty),
      new Date().toISOString()
    );
    return JSON.parse(Buffer.from(res).toString("utf8"));
  });
}

async function queryMedicineTraceability(regNo, batchNumber = "") {
  return withContract(async (contract) => {
    const res = await contract.evaluateTransaction("GetMedicineTraceability", regNo, batchNumber);
    return JSON.parse(Buffer.from(res).toString("utf8"));
  });
}

module.exports = {
  isFabricEnabled,
  submitCreateTransaction,
  submitConfirmReceipt,
  queryMedicineTraceability,
};
