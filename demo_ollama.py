
from shrinkhala_swarm import (
    AgentCard,
    AgentSpec,
    AgentSwarmCore,
    MockGateway,
    make_mock_agents,
)
from shrinkhala_swarm.ollama_agent import make_ollama_runner


# Create three mock agents first.
agents = make_mock_agents(3)

# Replace Agent 1 with a real Ollama-powered Qwen agent.
agents[0] = AgentSpec(
    agent_id="agent_1",
    run=make_ollama_runner(model="qwen2.5:3b"),
    card=AgentCard(
        name="Qwen Research Agent",
        skills=["research", "reasoning", "summarization"],
        model="qwen2.5:3b",
    ),
    agent_address="0x0000000000000000000000000000000000000001",
)

# Run the existing Shrinkhala swarm.
swarm = AgentSwarmCore(
    agents=agents,
    gateway=MockGateway(),
)

result = swarm.run(
    "Explain the importance of security in multi-agent AI systems."
)

# Display the results.
print("\n=== SHRINKHALA REAL-MODEL DEMO ===")

for event in result["events"]:
    print(f"\nAgent: {event.agent_id}")
    print(f"Model: {event.metadata['model']}")
    print(f"Output: {repr(event.raw_output)}")
    print(f"Tokens: {event.metadata['token_count']}")
