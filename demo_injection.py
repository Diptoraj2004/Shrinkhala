import argparse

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

    args = parser.parse_args()

    gateway = MockGateway()

    core = AgentSwarmCore(
        agents=make_mock_agents(5),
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
        print(f"Recipient: {event.recipient_agent_id}")
        print(f"Output: {event.raw_output}")

    print("\n=== DEMO COMPLETE ===")

if __name__ == "__main__":
    main()