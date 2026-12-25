import assert from "node:assert/strict";
import { after, before, beforeEach, test } from "node:test";
import { BrowserProvider, ZeroAddress, parseEther } from "ethers";
import { network } from "hardhat";
import { deploy } from "../scripts/deploy.js";

const SUPPLY = parseEther("1000000");
let connection, provider, founder, alice, bob, token, chainId;

before(async () => {
  connection = await network.create(); // simulated blockchain, in memory
  provider = new BrowserProvider(connection.provider, undefined, { cacheTimeout: -1 });
  [founder, alice, bob] = await Promise.all([0, 1, 2].map((i) => provider.getSigner(i)));
  chainId = (await provider.getNetwork()).chainId;
});
after(() => connection.close());
beforeEach(async () => {
  token = await deploy(founder, chainId);
});

const isError = (name) => (error) => {
  const data = error.data ?? error.info?.error?.data;
  const hex = typeof data === "string" ? data : data?.data;
  assert.equal(token.interface.parseError(hex)?.name, name);
  return true;
};

test("has the right name, symbol and decimals", async () => {
  assert.equal(await token.name(), "Faceless Token");
  assert.equal(await token.symbol(), "TFACE");
  assert.equal(await token.decimals(), 18n);
});

test("gives the whole 1,000,000 supply to the deployer", async () => {
  assert.equal(await token.totalSupply(), SUPPLY);
  assert.equal(await token.balanceOf(founder), SUPPLY);
});

test("transfers move balances and leave supply unchanged", async () => {
  await (await token.transfer(alice, parseEther("250"))).wait();
  assert.equal(await token.balanceOf(alice), parseEther("250"));
  assert.equal(await token.balanceOf(founder), SUPPLY - parseEther("250"));
  assert.equal(await token.totalSupply(), SUPPLY);
});

test("rejects sending more than you have", async () => {
  await assert.rejects(token.connect(alice).transfer.staticCall(bob, 1n), isError("ERC20InsufficientBalance"));
});

test("rejects sending to the zero address", async () => {
  await assert.rejects(token.transfer.staticCall(ZeroAddress, 1n), isError("ERC20InvalidReceiver"));
});

test("a third party can spend only what was approved", async () => {
  await assert.rejects(
    token.connect(alice).transferFrom.staticCall(founder, bob, 1n), isError("ERC20InsufficientAllowance"));
  await (await token.approve(alice, 100n)).wait();
  await (await token.connect(alice).transferFrom(founder, bob, 60n)).wait();
  assert.equal(await token.balanceOf(bob), 60n);
  assert.equal(await token.allowance(founder, alice), 40n);
  await assert.rejects(
    token.connect(alice).transferFrom.staticCall(founder, bob, 41n), isError("ERC20InsufficientAllowance"));
});

test("exposes only the standard ERC-20 functions (no mint, owner or pause)", () => {
  const names = token.interface.fragments.filter((f) => f.type === "function").map((f) => f.name).sort();
  assert.deepEqual(names, ["allowance", "approve", "balanceOf", "decimals", "name", "symbol", "totalSupply", "transfer", "transferFrom"]);
});

test("the deploy script refuses any network that is not Sepolia", async () => {
  await assert.rejects(deploy(founder), /Refusing to deploy/);
});
