'use strict';

const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

class RecordTransactionWorkload extends WorkloadModuleBase {
  constructor() {
    super();
    this.txIndex = 0;
    this.contractId = 'transaction';
    this.invokerIdentity = 'User1@org1.example.com';
    this.registryNos = ['M900001', 'M900002', 'M900003', 'M900004', 'M900005'];
  }

  async submitTransaction() {
    // This workload submits transaction records against a small set of registry
    // numbers so the benchmark focuses on ledger write speed rather than data
    // generation complexity.
    this.txIndex += 1;
    const regNo = this.registryNos[this.txIndex % this.registryNos.length];
    const request = {
      contractId: this.contractId,
      contractFunction: 'RecordTransaction',
      contractArguments: [
        `TX-${String(this.txIndex).padStart(6, '0')}`,
        regNo,
        'SOFCARE INTERNATIONAL (PVT) LTD',
        this.txIndex % 2 === 0 ? 'OSUSALA PHARMACY' : 'CITY PHARMACY',
        String(2500 + (this.txIndex % 500)),
        `2026-01-${String((this.txIndex % 28) + 1).padStart(2, '0')}`,
        'Genuine',
      ],
      invokerIdentity: this.invokerIdentity,
      readOnly: false,
    };

    return this.sutAdapter.sendRequests([request]);
  }

  async cleanup() {}
}

function createWorkloadModule() {
  return new RecordTransactionWorkload();
}

module.exports.createWorkloadModule = createWorkloadModule;
