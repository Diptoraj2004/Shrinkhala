"""
Compile the contract and deploy it to a local node (Foundry Anvil).

    python -m shrinkhala_blockchain.deploy

Writes the deployment file (address + ABI), default ./deployment.json.
Change the location with SHRINKHALA_DEPLOYMENT_FILE, the node with SHRINKHALA_RPC_URL.
"""
import json

from solcx import compile_source, get_installed_solc_versions, install_solc
from web3 import Web3

from . import config

SOLC_VERSION = "0.8.20"


def main():
    if SOLC_VERSION not in [str(v) for v in get_installed_solc_versions()]:
        install_solc(SOLC_VERSION)          # needs internet, only the first time

    source = config.CONTRACT_SOURCE.read_text()
    compiled = compile_source(source, output_values=["abi", "bin"], solc_version=SOLC_VERSION)
    _, iface = compiled.popitem()

    w3 = Web3(Web3.HTTPProvider(config.rpc_url()))
    assert w3.is_connected(), "Start Anvil first:  anvil"
    deployer = w3.eth.accounts[0]

    contract = w3.eth.contract(abi=iface["abi"], bytecode=iface["bin"])
    receipt = w3.eth.wait_for_transaction_receipt(contract.constructor().transact({"from": deployer}))

    path = config.deployment_file()
    path.write_text(json.dumps({"address": receipt.contractAddress, "abi": iface["abi"]}, indent=2))
    print("Deployed at", receipt.contractAddress)
    print("Saved to   ", path.resolve())


if __name__ == "__main__":
    main()
