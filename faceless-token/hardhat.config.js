import { createRequire } from "node:module";

// Use the compiler installed from npm, so builds use exactly the version in package-lock.json.
const require = createRequire(import.meta.url);

export default {
  solidity: {
    version: "0.8.39",
    path: require.resolve("solc/soljson.js"),
  },
};
