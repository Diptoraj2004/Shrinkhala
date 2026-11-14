"""
Compile the contract and deploy it to Ganache. Run once:  python 1_deploy.py
Writes deployment.json (address + ABI) which blockchain_client.py reads.
"""
import json
from solcx import compile_source, install_solc, get_installed_solc_versions
from web3 import Web3

RPC_URL = "http://127.0.0.1:8545"
SOLC_VERSION = "0.8.20"

if SOLC_VERSION not in [str(v) for v in get_installed_solc_versions()]:
    install_solc(SOLC_VERSION)          # needs internet, only the first time

with open("contracts/ShrinkhalaRegistry.sol") as f:
    source = f.read()

compiled = compile_source(source, output_values=["abi", "bin"], solc_version=SOLC_VERSION)
_, iface = compiled.popitem()

w3 = Web3(Web3.HTTPProvider(RPC_URL))
assert w3.is_connected(), "Start Ganache first:  ganache --chain.chainId 1337"
deployer = w3.eth.accounts[0]

contract = w3.eth.contract(abi=iface["abi"], bytecode=iface["bin"])
receipt = w3.eth.wait_for_transaction_receipt(contract.constructor().transact({"from": deployer}))

with open("deployment.json", "w") as f:
    json.dump({"address": receipt.contractAddress, "abi": iface["abi"]}, f, indent=2)
print("Deployed at", receipt.contractAddress)
