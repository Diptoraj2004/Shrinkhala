from __future__ import annotations

import os
import socket
from pathlib import Path
from urllib.parse import urlparse

import pytest


def _configured_rpc_is_ready() -> bool:
    parsed = urlparse(os.environ.get("SHRINKHALA_RPC_URL", "http://127.0.0.1:8545"))
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 8545
    try:
        with socket.create_connection((host, port), timeout=0.25):
            return True
    except OSError:
        return False


def _deployment_file_exists() -> bool:
    return Path(os.environ.get("SHRINKHALA_DEPLOYMENT_FILE", "deployment.json")).is_file()


@pytest.mark.skipif(
    not _configured_rpc_is_ready() or not _deployment_file_exists(),
    reason="Requires the configured EVM node and a freshly deployed deployment file",
)
def test_component_d_anvil_self_test():
    from shrinkhala_blockchain.self_test import main

    main()
