// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// Shrinkhala - Component D (Asitava)
/// One contract, five frozen functions (signatures unchanged).
/// Every function emits an event; the Python side turns each event into a
/// BlockchainEventRecord for E.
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

    // ---- Checkpoints are write-once --------------------------------------
    // A session has an "epoch" that starts at 0 and goes up by one every time
    // a compromise is reported (i.e. every rollback). A checkpoint is stored
    // under (session, epoch, turn) and can never be overwritten. After a
    // rollback, the turns that are re-run are stored in the NEW epoch, so the
    // old (discarded) hashes stay on-chain as history and nothing is changed.
    mapping(bytes32 => uint256) public epoch;
    mapping(bytes32 => mapping(uint256 => mapping(uint256 => bytes32))) public epochCheckpoints;
    // rollbackPoint[session][e] = turn we rolled back to when epoch e started
    mapping(bytes32 => mapping(uint256 => uint256)) public rollbackPoint;

    event AgentRegistered(address indexed agent, bytes32 agentCardHash, uint256 stake);
    event CheckpointCommitted(bytes32 indexed sessionId, uint256 turnId, bytes32 chainHash, uint256 epoch);
    event CompromiseReported(bytes32 indexed sessionId, uint256 triggeringTurnId, uint256 rollbackToTurnId, string reason, uint256 newEpoch);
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

    // 2. Save a chain hash for a turn. Write-once per (session, epoch, turn).
    function commitCheckpoint(bytes32 sessionId, uint256 turnId, bytes32 chainHash) external onlyOwner {
        require(chainHash != bytes32(0), "empty hash");
        uint256 e = epoch[sessionId];
        // After a rollback, turns at or before the rollback point are kept and must not change.
        if (e > 0) {
            require(turnId > rollbackPoint[sessionId][e], "turn is at or before the rollback point");
        }
        require(epochCheckpoints[sessionId][e][turnId] == bytes32(0), "checkpoint already committed");
        epochCheckpoints[sessionId][e][turnId] = chainHash;
        emit CheckpointCommitted(sessionId, turnId, chainHash, e);
    }

    // 3. Record that an injection was found and where we rolled back to.
    //    This also starts a new epoch, so turns after the rollback point can be re-run.
    function reportCompromise(
        bytes32 sessionId,
        uint256 triggeringTurnId,
        uint256 rollbackToTurnId,
        string calldata reason
    ) external onlyOwner {
        require(rollbackToTurnId < triggeringTurnId, "rollback must be earlier");
        uint256 newEpoch = epoch[sessionId] + 1;
        epoch[sessionId] = newEpoch;
        rollbackPoint[sessionId][newEpoch] = rollbackToTurnId;
        emit CompromiseReported(sessionId, triggeringTurnId, rollbackToTurnId, reason, newEpoch);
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
        require(a.authorized, "agent not authorized");
        require(a.stake > 0, "no stake left");
        require(amount > 0, "zero slash");
        if (amount > a.stake) {
            amount = a.stake; // never go below zero
        }
        a.stake -= amount;
        a.authorized = false;
        emit Slashed(agentAddress, amount, a.stake, reason);
    }

    // ---- Read-only helper -------------------------------------------------
    // The hash that is currently valid for a turn (0x00..00 if none).
    // Walks back through epochs, but stops at a rollback point: a turn that was
    // discarded by a rollback and not re-run is reported as empty.
    function getCheckpoint(bytes32 sessionId, uint256 turnId) external view returns (bytes32) {
        uint256 e = epoch[sessionId];
        while (true) {
            bytes32 h = epochCheckpoints[sessionId][e][turnId];
            if (h != bytes32(0)) {
                return h;
            }
            if (e == 0 || turnId > rollbackPoint[sessionId][e]) {
                return bytes32(0);
            }
            e = e - 1;
        }
    }
}
