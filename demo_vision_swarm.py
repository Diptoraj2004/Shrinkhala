
from shrinkhala_swarm import (
    AgentCard,
    AgentSpec,
    AgentSwarmCore,
    MockGateway,
    make_mock_agents,
)
from shrinkhala_swarm.vision_agent import make_vision_runner


# Vision-capable OpenRouter model
MODEL = "nvidia/nemotron-3.5-super-vl:free"

# Create a three-agent swarm.
agents = make_mock_agents(3)

# Replace Agent 1 with our real vision AI agent.
agents[0] = AgentSpec(
    agent_id="agent_1",
    run=make_vision_runner(
        image_path="test_image.png",
        model=MODEL,
    ),
    card=AgentCard(
        name="NVIDIA Vision Research Agent",
        skills=[
            "image_understanding",
            "visual_reasoning",
            "object_recognition",
        ],
        model=MODEL,
    ),
    agent_address="0x0000000000000000000000000000000000000001",
)

# Initialize the LangGraph-based swarm.
swarm = AgentSwarmCore(
    agents=agents,
    gateway=MockGateway(),
)

# Execute the workflow.
result = swarm.run(
    "Identify the shapes and colors in the supplied image. "
    "Answer in one short sentence."
)

# Display results.
print("\n=== SHRINKHALA VISION SWARM ===")

for event in result["events"]:
    print("\nAgent:", event.agent_id)
    print("Model:", event.metadata["model"])
    print("Tokens:", event.metadata["token_count"])
    print("Output:", event.raw_output)

print("\nTotal agents executed:", len(result["events"]))
