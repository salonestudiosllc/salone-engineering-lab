// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @title Faceless Token (TFACE)
/// @notice Learning project for test networks only. No monetary value. Not for sale.
/// @dev Fixed supply: every token is created once, in the constructor.
///      There is no owner, no mint function, and no way to pause or change balances.
contract FacelessToken is ERC20 {
    constructor() ERC20("Faceless Token", "TFACE") {
        // decimals() is 18, so 1 TFACE is stored as 10^18 units.
        _mint(msg.sender, 1_000_000 * 10 ** decimals());
    }
}
