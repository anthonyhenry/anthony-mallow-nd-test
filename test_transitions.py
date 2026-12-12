from episode_loader import load_episode

from engine import (
    build_node_registry,
    parse_model_response,
    resolve_transition
)


episode = load_episode()

nodes = build_node_registry(
    episode["spans"]
)


tests = [
    {
        "name": "Normal conversation",
        "response": (
            '<character name="yanis"/> '
            '[worried] I really need those shells!'
        ),
        "expected_destination": None
    },
    {
        "name": "Movement",
        "response": '<transition outcome="DUNES"/>',
        "expected_destination": "to_dunes"
    },
    {
        "name": "Clue discovery",
        "response": (
            '<character name="yanis"/> '
            '[curious] I saw Pompon this morning! '
            '<transition outcome="CLUE"/>'
        ),
        "expected_destination": "clue"
    },
    {
        "name": "Decoration discovery",
        "response": (
            '<character name="yanis"/> '
            '[enthusiastic] Great idea! '
            '<context key="decoration" '
            'value="colorful wooden spoons"/> '
            '<transition outcome="DECORATION"/>'
        ),
        "expected_destination": "decoration_found"
    },
    {
        "name": "Shell discovery",
        "response": '<transition outcome="SHELLS"/>',
        "expected_destination": "discovery"
    }
]


for test in tests:

    print(f"\nTEST: {test['name']}")

    parsed = parse_model_response(
        test["response"]
    )

    print("Dialogue:", parsed["dialogue"])
    print("Transitions:", parsed["transitions"])
    print("Context updates:", parsed["context_updates"])

    destination = None

    if parsed["transitions"]:

        destination = resolve_transition(
            nodes,
            "loop",
            parsed["transitions"][0]
        )

    print("Destination:", destination)

    assert destination == test["expected_destination"]

    print("PASSED")

print("\nTEST: Invalid transitions")

invalid_outcomes = [
    "FLY_TO_MARS",
    "WIN_GAME",
    "RESCUE",
    "PLACE"
]

for outcome in invalid_outcomes:

    try:

        destination = resolve_transition(
            nodes,
            "loop",
            outcome
        )

    except ValueError as error:

        print(f"Correctly rejected {outcome}:")
        print(error)

    else:

        raise AssertionError(
            f"Invalid outcome was accepted: {outcome}"
        )

print("\nAll invalid transition tests passed.")