
from shrinkhala_swarm import (
    AgentCard,
    AgentSpec,
    AgentSwarmCore,
    MockGateway,
)
from shrinkhala_swarm.ollama_agent import make_ollama_runner


MODEL = "qwen2.5:3b"

# Each agent performs real inference using the local Ollama model.
# We assign different responsibilities through their task instructions.

roles = [
    (
        "agent_1",
        "Researcher",
        "Explain what prompt injection is in two short sentences.",
    ),
    (
        "agent_2",
        "Reviewer",
        "Review the previous agent's explanation. "
        "Identify one missing security consideration in one sentence.",
    ),
    (
        "agent_3",
        "Finalizer",
        "Using the previous agents' findings, write a concise "
        "final explanation of prompt injection and its main risk.",
    ),
]

agents = []

for agent_id, role_name, role_instruction in roles:
    base_runner = make_ollama_runner(model=MODEL)

    def make_role_runner(runner, instruction):
        def run(task, context):
            return runner(
                task=f"{instruction}\n\nOriginal task: {task}",
                context=context,
            )
        return run

    agents.append(
        AgentSpec(
            agent_id=agent_id,
            run=make_role_runner(base_runner, role_instruction),
            card=AgentCard(
                name=role_name,
                skills=[role_name.lower()],
                model=MODEL,
            ),
            agent_address=(
                f"0x{len(agents) + 1:040x}"
            ),
        )
    )


swarm = AgentSwarmCore(
    agents=agents,
    gateway=MockGateway(),
)

result = swarm.run(
    "Explain prompt injection attacks and their security risks."
)

print("\n=== SHRINKHALA REAL MULTI-AGENT SWARM ===")

total_tokens = 0

for event in result["events"]:
    print("\nAgent:", event.agent_id)
    print("Model:", event.metadata["model"])
    print("Tokens:", event.metadata["token_count"])
    print("Output:", event.raw_output)

    total_tokens += event.metadata["token_count"]

print("\nTotal agents executed:", len(result["events"]))
print("Total generated tokens:", total_tokens)
print("\n=== INTER-AGENT MESSAGE ROUTING ===")

for event in result["events"]:
    print(
        f"{event.agent_id} -> "
        f"{event.recipient_agent_id or 'END'}"
    )