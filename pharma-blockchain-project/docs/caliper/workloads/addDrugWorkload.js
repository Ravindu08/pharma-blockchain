'use strict';

const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

class AddDrugWorkload extends WorkloadModuleBase {
  constructor() {
    super();
    this.txIndex = 0;
    this.contractId = 'registry';
    this.invokerIdentity = 'User1@org1.example.com';
  }

  async submitTransaction() {
    // This workload generates 200 unique registry entries so Caliper can measure
    // how quickly the chaincode handles repeated AddDrugToRegistry calls.
    this.txIndex += 1;
    const regNo = `M9${String(this.txIndex).padStart(5, '0')}`;
    const drug = {
      brand: `CALIPER DRUG ${this.txIndex}`,
      manufacturer: this.txIndex % 2 === 0 ? 'CONCEPT PHARMACEUTICALS LTD' : 'RELIANCE LIFE SCIENCES (PVT) LTD',
      regNo,
      country: this.txIndex % 2 === 0 ? 'INDIA' : 'SRI LANKA',
      validation: 'FULL',
    };

    const request = {
      contractId: this.contractId,
      contractFunction: 'AddDrugToRegistry',
      contractArguments: [drug.brand, drug.manufacturer, drug.regNo, drug.country, drug.validation],
      invokerIdentity: this.invokerIdentity,
      readOnly: false,
    };

    return this.sutAdapter.sendRequests([request]);
  }

  async cleanup() {}
}

function createWorkloadModule() {
  return new AddDrugWorkload();
}

module.exports.createWorkloadModule = createWorkloadModule;
