// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// Shrinkhala - Component D (Asitava)
/// One contract, five frozen functions. Every function emits an event,
/// and the Python side turns each event into a BlockchainEventRecord for E.
contract ShrinkhalaRegistry {
    // The gateway (whoever deploys) is the only one allowed to write.
    address public owner;

    // Every agent starts with this much stake when it registers.
    uint256 public constant INITIAL_STAKE = 1000;

    struct Agent {
        bytes32 agentCardHash;   // SHA-256 of the Agent Card (Option 3)
        bool registered;
        bool authorized;         // false after slash/compromise until reauthorize()
        uint256 stake;           // what is left to lose (Option 1)
        bytes32 lastCheckpoint;  // set when re-authorized
    }

    mapping(address => Agent) public agents;
    // sessionId => turnId => chain hash   (the on-chain checkpoint, Option 2)
    mapping(bytes32 => mapping(uint256 => bytes32)) public checkpoints;

    event AgentRegistered(address indexed agent, bytes32 agentCardHash, uint256 stake);
    event CheckpointCommitted(bytes32 indexed sessionId, uint256 turnId, bytes32 chainHash);
    event CompromiseReported(bytes32 indexed sessionId, uint256 triggeringTurnId, uint256 rollbackToTurnId, string reason);
    event Reauthorized(address indexed agent, bytes32 newCheckpointHash);
    event Slashed(address indexed agent, uint256 amount, uint256 remainingStake, string reason);

    modifier onlyOwner() {
        require(msg.sender == owner, "only gateway");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    // 1. Register an agent: store its Agent Card hash and give it a starting stake.
    function registerAgent(bytes32 agentCardHash, address agentAddress) external onlyOwner {
        require(!agents[agentAddress].registered, "already registered");
        agents[agentAddress] = Agent(agentCardHash, true, true, INITIAL_STAKE, bytes32(0));
        emit AgentRegistered(agentAddress, agentCardHash, INITIAL_STAKE);
    }

    // 2. Save a chain hash for a turn so it cannot be quietly changed later.
    function commitCheckpoint(bytes32 sessionId, uint256 turnId, bytes32 chainHash) external onlyOwner {
        checkpoints[sessionId][turnId] = chainHash;
        emit CheckpointCommitted(sessionId, turnId, chainHash);
    }

    // 3. Record that an injection was found and where we rolled back to.
    function reportCompromise(
        bytes32 sessionId,
        uint256 triggeringTurnId,
        uint256 rollbackToTurnId,
        string calldata reason
    ) external onlyOwner {
        require(rollbackToTurnId < triggeringTurnId, "rollback must be earlier");
        emit CompromiseReported(sessionId, triggeringTurnId, rollbackToTurnId, reason);
    }

    // 4. Let a healed agent work again, tied to its clean checkpoint hash.
    function reauthorize(address agentAddress, bytes32 newCheckpointHash) external onlyOwner {
        Agent storage a = agents[agentAddress];
        require(a.registered, "unknown agent");
        require(!a.authorized, "already authorized");
        require(a.stake > 0, "no stake left");
        a.authorized = true;
        a.lastCheckpoint = newCheckpointHash;
        emit Reauthorized(agentAddress, newCheckpointHash);
    }

    // 5. Burn part of the stake and switch the agent off. 'amount' is
    //    decided in Python (slashing_policy.py) from the detector confidence.
    function slash(address agentAddress, uint256 amount, string calldata reason) external onlyOwner {
        Agent storage a = agents[agentAddress];
        require(a.registered, "unknown agent");
        if (amount > a.stake) {
            amount = a.stake; // never go below zero
        }
        a.stake -= amount;
        a.authorized = false;
        emit Slashed(agentAddress, amount, a.stake, reason);
    }
}
