# Faceless Token (TFACE)

A learning project by SALONE STUDIOS LLC. **Test networks only. No monetary value. Not for sale.**

The name is a working name. Unrelated tokens called FACE and FACELESS already trade publicly,
so the symbol here is TFACE ("test FACE").

| Setting | Value |
|---|---|
| Type | ERC-20, built on OpenZeppelin's library |
| Supply | 1,000,000, fixed. No more can ever be created |
| Who gets it | The wallet that deploys it |
| Special powers | None: no owner, minting, pausing or fees |

## Run the tests (free, no wallet)

Needs Node.js (tested with version 22.24). From this folder:

```bash
npm ci
npm test
```

Expected: `# pass 8` and `# fail 0`. The tests run on a simulated blockchain in memory.

## Put it on the Sepolia test network

**Status: NOT YET DONE.** Create a new, throwaway wallet first. Never use one that holds real money.

### In a browser (recommended, no key in any file)

1. Install the MetaMask browser extension, create a new wallet and switch its network to **Sepolia**.
2. Get free test ETH from a Sepolia faucet. Never pay for test ETH.
3. Open https://remix.ethereum.org, create `FacelessToken.sol` and paste in
   [contracts/FacelessToken.sol](contracts/FacelessToken.sol).
4. **Solidity Compiler** tab: choose version **0.8.39**, then **Compile**.
5. **Deploy & Run** tab: set the environment to your MetaMask wallet and select `FacelessToken`.
6. Click **Deploy**. Before confirming, check that MetaMask says **Sepolia**. If it says
   **Ethereum Mainnet**, cancel: that costs real money.
7. Copy the contract address and look it up on https://sepolia.etherscan.io.

**Proof it worked:** Etherscan shows Faceless Token, TFACE, with a supply of 1,000,000.

### From a terminal

Set `SEPOLIA_RPC_URL` and `TEST_PRIVATE_KEY` (throwaway wallet only) as environment variables, then
run `npm run deploy:sepolia`. The script refuses every network except Sepolia.

## What each file teaches

| File | You learn |
|---|---|
| `contracts/FacelessToken.sol` | What a smart contract is, and reusing audited code |
| `test/FacelessToken.test.js` | Proving code works, including that bad actions fail |
| `scripts/deploy.js` | Publishing code to a network, with a safety check |

## Known limits

- OpenZeppelin's library is audited. This project as a whole is not.
- `npm audit` reports issues in the development tools (`hardhat`, `solc`). They run only on the
  developer's machine and are not part of the token.
- Selling or listing a token raises securities, tax and money-transmission questions. Talk to a
  crypto attorney first.
