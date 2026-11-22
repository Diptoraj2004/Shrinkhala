
from shrinkhala_swarm import (
    AgentCard,
    AgentSpec,
    AgentSwarmCore,
    MockGateway,
    make_mock_agents,
)
from shrinkhala_swarm.model_provider import make_model_runner


MODEL = "liquid/lfm-3-1.7b:free"

# Create three agents.
agents = make_mock_agents(3)

# Replace the first mock agent with a real OpenRouter AI agent.
agents[0] = AgentSpec(
    agent_id="agent_1",
    run=make_model_runner(
        provider="openrouter",
        model=MODEL,
    ),
    card=AgentCard(
        name="OpenRouter Research Agent",
        skills=["research", "reasoning", "summarization"],
        model=MODEL,
    ),
    agent_address="0x0000000000000000000000000000000000000001",
)

# Initialize the LangGraph-based swarm.
swarm = AgentSwarmCore(agents, MockGateway())

# Execute the multi-agent workflow.
result = swarm.run(
    "In exactly two short sentences, explain how AI agents collaborate."
)

# Display the output of every agent.
for event in result["events"]:
    print("\nAgent:", event.agent_id)
    print("Model:", event.metadata["model"])
    print("Tokens:", event.metadata["token_count"])
    print("Output:", event.raw_output)

print("\nTotal agents executed:", len(result["events"]))
