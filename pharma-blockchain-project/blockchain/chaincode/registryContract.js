/*
 * RegistryContract stores and retrieves genuine drug registry records.
 *
 * This chaincode is intentionally simple and readable for learning purposes.
 * Each record is keyed by REG.NO., which is the unique identifier used here.
 */

'use strict';

const { Contract } = require('fabric-contract-api');

class RegistryContract extends Contract {
    // Called when the contract is initialized on the channel.
    // We only log a message here so it is clear the chaincode started correctly.
    async InitLedger(ctx) {
        console.log('RegistryContract: initialization complete.');
    }

    // Adds a single drug record to the registry.
    // The record is stored using regNo as the ledger key.
    async AddDrugToRegistry(ctx, brand, manufacturer, regNo, country, validation) {
        if (!brand || !manufacturer || !regNo || !country || !validation) {
            throw new Error('All fields are required: brand, manufacturer, regNo, country, validation.');
        }

        const exists = await this.DrugExists(ctx, regNo);
        if (exists) {
            throw new Error(`A drug record already exists for REG.NO. ${regNo}.`);
        }

        const drugRecord = {
            docType: 'drug',
            regNo,
            brand,
            manufacturer,
            country,
            validation,
        };

        await ctx.stub.putState(regNo, Buffer.from(JSON.stringify(drugRecord)));
        return JSON.stringify(drugRecord);
    }

    // Retrieves one drug record by REG.NO.
    // A clear error is thrown if the record is missing.
    async GetDrugByRegNo(ctx, regNo) {
        const drugBytes = await ctx.stub.getState(regNo);
        if (!drugBytes || drugBytes.length === 0) {
            throw new Error(`No drug record found for REG.NO. ${regNo}.`);
        }

        return drugBytes.toString();
    }

    // Checks whether a drug record already exists for the given REG.NO.
    async DrugExists(ctx, regNo) {
        const drugBytes = await ctx.stub.getState(regNo);
        return drugBytes && drugBytes.length > 0;
    }

    // Returns every drug registry entry stored on the ledger.
    // This is useful for simple dashboard listing and review screens.
    async GetAllDrugs(ctx) {
        const allResults = [];
        const iterator = await ctx.stub.getStateByRange('', '');

        while (true) {
            const result = await iterator.next();
            if (result.value && result.value.value.toString()) {
                const rawValue = result.value.value.toString('utf8');
                let record;

                try {
                    record = JSON.parse(rawValue);
                } catch (error) {
                    record = rawValue;
                }

                allResults.push({
                    Key: result.value.key,
                    Record: record,
                });
            }

            if (result.done) {
                await iterator.close();
                break;
            }
        }

        return JSON.stringify(allResults);
    }
}

module.exports = RegistryContract;
