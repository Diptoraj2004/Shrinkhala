# Shrinkhala - Component D (Blockchain Layer) - Asitava

RUN IN THIS ORDER (inside this folder):
  0. pip install -r requirements.txt     (once)
     Terminal 1:  npx ganache            (leave open)
  1. python 1_deploy.py      compile + deploy contract to Ganache
  2. python 2_self_test.py   check all 5 functions
  3. python 3_demo.py        full story with explanations

Support files (never run directly, imported by the scripts above):
  contracts/ShrinkhalaRegistry.sol  the smart contract
  models.py                         BlockchainEventRecord / ChainEventType
  slashing_policy.py                confidence -> slash amount (our contribution)
  blockchain_client.py              Web3.py wrapper, returns records for Component E
