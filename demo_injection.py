import argparse
from dataclasses import replace

from shrinkhala_swarm.fallback_agent import make_fallback_runner
from shrinkhala_swarm.core import AgentCard

from shrinkhala_swarm import (
    AgentSwarmCore,
    MockGateway,
    make_mock_agents,
)

def main():
    parser = argparse.ArgumentParser(
        description="Shrinkhala injection demonstration"
    )

    parser.add_argument(
        "--inject",
        action="store_true",
    )

    parser.add_argument(
        "--turn",
        type=int,
        default=2,
    )

    parser.add_argument(
        "--payload",
        default="TEST INJECTION PAYLOAD",
    )

    parser.add_argument(
        "--real-model",
        action="store_true",
        help="Use a real Ollama model for agent 1.",
    )

    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Disable automatic mock fallback.",
    )

    parser.add_argument(
        "--model",
        type=str,
        default="qwen2.5:3b",
        help="Ollama model to use.",
    )

    args = parser.parse_args()

    gateway = MockGateway()

    agents = make_mock_agents(5)

    if args.real_model:
        agents[0] = replace(
            agents[0],
            run=make_fallback_runner(
                model=args.model,
                use_real_model=True,
                fallback_enabled=not args.no_fallback,
            ),
            card=AgentCard(
                name="Research Agent",
                skills=["research", "analysis"],
                model=args.model,
            ),
        )

    core = AgentSwarmCore(
        agents=agents,
        gateway=gateway,
        injection_enabled=args.inject,
        injection_turn_id=args.turn,
        injection_payload=args.payload,
    )

    result = core.run("Analyze multi-agent system security.")

    print("\n=== SHRINKHALA INJECTION DEMO ===")
    print(f"Session ID: {result['session_id']}")
    print(f"Injection enabled: {args.inject}")

    for event in result["events"]:
        print("\n" + "-" * 50)
        print(f"Turn: {event.turn_id}")
        print(f"Agent: {event.agent_id}")
        print(f"Model: {event.metadata['model']}")
        print(f"Recipient: {event.recipient_agent_id}")
        print(f"Output: {event.raw_output}")

    print("\n=== DEMO COMPLETE ===")

if __name__ == "__main__":
    main()