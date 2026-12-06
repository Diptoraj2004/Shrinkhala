# Shrinkhala - Component D (Blockchain Layer) - Asitava

Solidity contract + Web3.py client, tested against a local **Foundry Anvil** node
(Ganache was sunset in 2023).

## Run (from the repository root)

One-time setup:
```
python -m pip install -e ".[test]"
curl -L https://foundry.paradigm.xyz | bash      # installs foundryup
foundryup                                         # installs anvil
```

Then, in order:
```
anvil                                             # Terminal 1, leave open
python -m shrinkhala_blockchain.deploy            # Terminal 2: compile + deploy
python -m shrinkhala_blockchain.self_test         # tests 1-10
python -m shrinkhala_blockchain.demo              # safe default: no slash without corroboration
python -m shrinkhala_blockchain.demo --demo-second-signal  # optional synthetic teaching signal only
```
`self_test` and `demo` use a fresh wallet and session on every run, so any order and any
number of repeats works. The default demo fails closed and does not slash without an independent
second signal. The `--demo-second-signal` option is a synthetic teaching flag, not independent
evidence. Restarting Anvil wipes the chain: run `deploy` again.

## Settings (environment variables, optional)
| Variable | Default |
|---|---|
| `SHRINKHALA_RPC_URL` | `http://127.0.0.1:8545` |
| `SHRINKHALA_DEPLOYMENT_FILE` | `deployment.json` in the current folder (git-ignored) |

## Files
- `contracts/ShrinkhalaRegistry.sol` - the contract (5 frozen functions + `getCheckpoint` view)
- `models.py` - `BlockchainEventRecord`, `AgentState`, shared enums
- `slashing_policy.py` - confidence -> slash amount; slashes only on CONFIRMED_INJECTION + second signal
- `blockchain_client.py` - Web3.py wrapper; every record has `details["gas_used"]`
- `deploy.py`, `self_test.py`, `demo.py` - run as modules (`python -m ...`)
- `config.py` - RPC URL and deployment-file path
- `CHANGES.md` - dated list of changes and open questions

## Frontend helper
```python
chain.get_agent_state(address)   # -> AgentState(authorized, stake, last_checkpoint) or None if unregistered
chain.get_checkpoint(session_id, turn_id)   # -> 64-hex hash currently valid for that turn, or None
```
