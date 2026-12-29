/*
 * TransactionContract stores and retrieves drug movement transactions.
 *
 * This chaincode is intentionally written in a beginner-friendly style.
 * Each record is keyed by txId, and the module keeps only real transaction data.
 */

'use strict';

const { Contract } = require('fabric-contract-api');

class TransactionContract extends Contract {
    // Called when the contract is initialized on the channel.
    // We only log a message so it is easy to confirm startup.
    async InitLedger(ctx) {
        console.log('TransactionContract: initialization complete.');
    }

    // Records one transaction on the ledger.
    // The status is restricted to Genuine or Flagged so the dashboard stays simple.
    async RecordTransaction(ctx, txId, regNo, sender, receiver, quantity, dateSent, status) {
        if (!txId || !regNo || !sender || !receiver || !quantity || !dateSent || !status) {
            throw new Error('All fields are required: txId, regNo, sender, receiver, quantity, dateSent, status.');
        }

        const normalizedStatus = status.trim();
        if (normalizedStatus !== 'Genuine' && normalizedStatus !== 'Flagged') {
            throw new Error('status must be either "Genuine" or "Flagged".');
        }

        const exists = await this.TransactionExists(ctx, txId);
        if (exists) {
            throw new Error(`A transaction record already exists for txId ${txId}.`);
        }

        const transaction = {
            docType: 'transaction',
            txId,
            regNo,
            sender,
            receiver,
            quantity: Number(quantity),
            dateSent,
            status: normalizedStatus,
        };

        await ctx.stub.putState(txId, Buffer.from(JSON.stringify(transaction)));
        return JSON.stringify(transaction);
    }

    // Returns every transaction that matches a given drug registration number.
    // This uses a rich query over the docType and regNo fields.
    async GetTransactionHistory(ctx, regNo) {
        const query = {
            selector: {
                docType: 'transaction',
                regNo,
            },
        };

        const results = await this._queryLedger(ctx, JSON.stringify(query));
        return JSON.stringify(results);
    }

    // Returns every transaction stored on the ledger.
    // The API bridge can sort these by date and show the newest records first.
    async GetAllTransactions(ctx) {
        const query = {
            selector: {
                docType: 'transaction',
            },
        };

        const results = await this._queryLedger(ctx, JSON.stringify(query));
        return JSON.stringify(results);
    }

    // Retrieves one transaction by txId.
    // A clear error is thrown if the transaction is missing.
    async GetTransactionById(ctx, txId) {
        const transactionBytes = await ctx.stub.getState(txId);
        if (!transactionBytes || transactionBytes.length === 0) {
            throw new Error(`No transaction record found for txId ${txId}.`);
        }

        return transactionBytes.toString();
    }

    // Checks whether a transaction already exists for the given txId.
    async TransactionExists(ctx, txId) {
        const transactionBytes = await ctx.stub.getState(txId);
        return transactionBytes && transactionBytes.length > 0;
    }

    // Small helper that runs a rich query and formats the results for the caller.
    async _queryLedger(ctx, queryString) {
        const iterator = await ctx.stub.getQueryResult(queryString);
        const allResults = [];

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

        return allResults;
    }
}

module.exports = TransactionContract;
