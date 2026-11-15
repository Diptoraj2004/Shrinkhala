"""Settings in one place. Change them with environment variables, no code edits.

    SHRINKHALA_RPC_URL           default http://127.0.0.1:8545   (Anvil's default)
    SHRINKHALA_DEPLOYMENT_FILE   default deployment.json         (in the current folder)
"""
import os
from pathlib import Path

CONTRACT_SOURCE = Path(__file__).parent / "contracts" / "ShrinkhalaRegistry.sol"


def rpc_url() -> str:
    return os.environ.get("SHRINKHALA_RPC_URL", "http://127.0.0.1:8545")


def deployment_file() -> Path:
    return Path(os.environ.get("SHRINKHALA_DEPLOYMENT_FILE", "deployment.json"))
