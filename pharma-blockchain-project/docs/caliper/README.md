# Caliper Benchmark

This folder contains a very small Hyperledger Caliper setup for the two Fabric chaincodes.

The goal is not to produce a production benchmark suite. It is a short, readable benchmark that can be used in an academic defense to show that the chaincode is able to process repeated registry and transaction writes under load.

## Files

- `network-config.yaml` points Caliper at the Fabric test-network and its chaincodes.
- `benchmark-config.yaml` defines two rounds: one for `AddDrugToRegistry` and one for `RecordTransaction`.
- `workloads/addDrugWorkload.js` generates repeated registry writes.
- `workloads/recordTransactionWorkload.js` generates repeated transaction writes.

## Run Commands

1. Start the Fabric test-network first.
2. Install the benchmark workspace dependencies:

```bash
cd docs/caliper
npm install
```

3. Run the benchmark with Caliper. Use either a global installation or `npx`:

```bash
# Option A: global Caliper CLI
caliper launch manager \
  --caliper-workspace . \
  --caliper-networkconfig network-config.yaml \
  --caliper-benchconfig benchmark-config.yaml \
  --caliper-flow-only-test

# Option B: npx
npx caliper launch manager \
  --caliper-workspace . \
  --caliper-networkconfig network-config.yaml \
  --caliper-benchconfig benchmark-config.yaml \
  --caliper-flow-only-test
```

## Report Location

Caliper writes the HTML report into the report output folder created inside the workspace you pass with `--caliper-workspace`. If you run the commands above from this folder, look for the newest `report.html` under `docs/caliper/` after the run finishes.

## What the Numbers Mean

- Throughput is the number of successful transactions per second during the benchmark.
- Latency is the time between submitting a transaction and getting the confirmation back.
- Higher throughput is better.
- Lower latency is better.
- In your evaluation chapter, you can explain that throughput shows the system's capacity under load, while latency shows how quickly each request is completed.
