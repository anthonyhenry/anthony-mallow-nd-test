from episode_loader import load_episode

from engine import (
    build_node_registry,
    build_span_registry
)

from game_actions import (
    create_initial_game_state,
    initialize_span_context
)

from node_runner import run_until_input


episode = load_episode()

main = episode["main"]
places = episode["places"]
spans = episode["spans"]

nodes = build_node_registry(spans)

span_registry = build_span_registry(
    main,
    spans
)

player_name = "Anthony"


def fresh_state():

    game_state = create_initial_game_state(main)

    initialize_span_context(
        game_state,
        span_registry["beach"]
    )

    return game_state


def run_test_node(node_id, game_state):

    return run_until_input(
        nodes,
        span_registry,
        "beach",
        node_id,
        game_state,
        places,
        player_name
    )


# --------------------------------
# Test 1: Wait for player input
# --------------------------------

print("\nTEST 1: Wait for player input")

game_state = fresh_state()

result = run_test_node(
    "loop",
    game_state
)

assert result["status"] == "waiting_for_input"
assert result["current_node"] == "loop"

print("PASSED")


# --------------------------------
# Test 2: Location movement
# --------------------------------

print("\nTEST 2: Location movement")

game_state = fresh_state()

result = run_test_node(
    "to_dunes",
    game_state
)

assert game_state["place"] == "dunes"

assert result["current_node"] == "arrival"

assert result["status"] == "automatic_turn"

print("Execution log:", result["execution_log"])

print("PASSED")


# --------------------------------
# Test 3: Clue discovery
# --------------------------------

print("\nTEST 3: Clue discovery")

game_state = fresh_state()

result = run_test_node(
    "clue",
    game_state
)

assert "stand" in game_state["clues"]

assert result["current_node"] == "loop"

assert result["status"] == "waiting_for_input"

print("PASSED")


# --------------------------------
# Test 4: First decoration
# --------------------------------

print("\nTEST 4: First decoration")

game_state = fresh_state()

game_state["decoration"] = "colorful wooden spoons"

result = run_test_node(
    "decoration_found",
    game_state
)

assert game_state["decorations"] == [
    "colorful wooden spoons"
]

assert game_state["decoration"] == ""

assert result["current_node"] == "loop"

assert result["status"] == "waiting_for_input"

print("PASSED")


# --------------------------------
# Test 5: Third decoration
# --------------------------------

print("\nTEST 5: Third decoration")

game_state = fresh_state()

game_state["decorations"] = [
    "colorful wooden spoons",
    "smooth pebbles"
]

game_state["decoration"] = "driftwood"

result = run_test_node(
    "decoration_found",
    game_state
)

assert len(game_state["decorations"]) == 3

assert result["status"] == "completed"

assert result["current_node"] == "exit"

assert len(result["messages"]) > 0

assert any(
    entry["node"] == "decoration_next"
    and entry["action"] == "skipped"
    for entry in result["execution_log"]
)

print("Decoration list:", game_state["decoration_list"])

print("Execution log:", result["execution_log"])

print("Ending dialogue:")

for message in result["messages"]:

    print(
        message["speaker"],
        ":",
        message["content"]
    )

print("PASSED")


# --------------------------------
# Test 6: Culprit discovery
# --------------------------------

print("\nTEST 6: Culprit discovery")

game_state = fresh_state()

game_state["place"] = "dunes"

result = run_test_node(
    "discovery",
    game_state
)

assert game_state["culprit_found"] is True

assert result["current_node"] == "loop"

assert result["status"] == "waiting_for_input"

assert len(result["messages"]) > 0

print("PASSED")


# --------------------------------
# Test 7: Opening span progression
# --------------------------------

print("\nTEST 7: Opening span progression")

game_state = create_initial_game_state(main)

result = run_until_input(
    nodes,
    span_registry,
    "opening",
    "opening",
    game_state,
    places,
    player_name
)

assert result["current_span"] == "beach"

assert result["current_node"] == "loop"

assert result["status"] == "waiting_for_input"

assert "decoration" in game_state

assert len(result["messages"]) > 0

print("PASSED")


# --------------------------------
# Test 8: Rescue sequence
# --------------------------------

print("\nTEST 8: Rescue sequence")

game_state = fresh_state()

result = run_test_node(
    "rescue",
    game_state
)

assert len(game_state["decorations"]) >= 3

assert result["status"] == "completed"

assert len(result["messages"]) > 0

print("PASSED")


# --------------------------------
# Test 9: Automatic execution limit
# --------------------------------

print("\nTEST 9: Automatic execution limit")

game_state = fresh_state()

try:

    run_until_input(
        nodes,
        span_registry,
        "beach",
        "decoration_found",
        game_state,
        places,
        player_name,
        max_steps=1
    )

except RuntimeError as error:

    assert "exceeded" in str(error)

    print("PASSED")

else:

    raise AssertionError(
        "Expected execution limit to be reached."
    )


print("\nAll 9 node runner tests passed!")