
from shrinkhala_swarm import (
    AgentResult,
    AgentSpec,
    AgentSwarmCore,
    MockGateway,
    make_mock_agents,
)


def test_agents_receive_only_addressed_messages():
    agents = make_mock_agents(3)
    received = {}

    def make_runner(agent_id):
        def run(task, context):
            received[agent_id] = list(
                context.get("prior_turns", [])
            )
            return AgentResult(
                raw_output=f"Message from {agent_id}",
                token_count=5,
            )

        return run

    for index, agent in enumerate(agents):
        agents[index] = AgentSpec(
            agent_id=agent.agent_id,
            run=make_runner(agent.agent_id),
            card=agent.card,
            agent_address=agent.agent_address,
        )

    swarm = AgentSwarmCore(
        agents=agents,
        gateway=MockGateway(),
    )

    result = swarm.run("Test message routing")

    assert len(result["events"]) == 3

    # Agent 1 receives no previous messages.
    assert received["agent_1"] == []

    # Agent 2 receives Agent 1's output.
    assert received["agent_2"] == [
        {
            "agent_id": "agent_1",
            "raw_output": "Message from agent_1",
        }
    ]

    # Agent 3 receives Agent 2's output, not Agent 1's.
    assert received["agent_3"] == [
        {
            "agent_id": "agent_2",
            "raw_output": "Message from agent_2",
        }
    ]
