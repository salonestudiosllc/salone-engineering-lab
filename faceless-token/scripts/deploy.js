// Deploys FacelessToken to the Sepolia TEST network. Refuses every other network.
//
// Needs two environment variables (never commit them, never paste them in a chat):
//   SEPOLIA_RPC_URL   address of a Sepolia node
//   TEST_PRIVATE_KEY  key of a THROWAWAY wallet that has never held real money
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { ContractFactory, JsonRpcProvider, Wallet } from "ethers";

export const SEPOLIA_CHAIN_ID = 11155111n;

export async function deploy(signer, allowedChainId = SEPOLIA_CHAIN_ID) {
  const { chainId } = await signer.provider.getNetwork();
  if (chainId !== allowedChainId) {
    throw new Error(`Refusing to deploy: chain ${chainId} is not the allowed test network (${allowedChainId}).`);
  }
  const file = new URL("../artifacts/contracts/FacelessToken.sol/FacelessToken.json", import.meta.url);
  const { abi, bytecode } = JSON.parse(await readFile(file, "utf8"));
  const token = await new ContractFactory(abi, bytecode, signer).deploy();
  await token.waitForDeployment();
  return token;
}

async function main() {
  const { SEPOLIA_RPC_URL, TEST_PRIVATE_KEY } = process.env;
  if (!SEPOLIA_RPC_URL || !TEST_PRIVATE_KEY) {
    throw new Error("Set SEPOLIA_RPC_URL and TEST_PRIVATE_KEY first. See README.md.");
  }
  const signer = new Wallet(TEST_PRIVATE_KEY, new JsonRpcProvider(SEPOLIA_RPC_URL));
  const address = await (await deploy(signer)).getAddress();
  console.log(`Deployed: https://sepolia.etherscan.io/token/${address}`);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
