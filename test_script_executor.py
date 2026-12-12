from episode_loader import load_episode

from game_actions import (
    create_initial_game_state,
    initialize_span_context
)

from engine import (
    build_node_registry,
    get_node
)

from script_executor import (
    execute_run_block,
    evaluate_condition
)


episode = load_episode()

main = episode["main"]
places = episode["places"]
beach_span = episode["spans"]["02_beach.yaml"]

nodes = build_node_registry(
    episode["spans"]
)

game_state = create_initial_game_state(main)

initialize_span_context(
    game_state,
    beach_span
)

player_name = "Anthony"


# --------------------------------
# Test 1: Location movement
# --------------------------------

print("\nTEST 1: Location movement")

game_state["no_progress"] = 2

node = get_node(nodes, "to_dunes")

changes = execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

print("Changes:", changes)

assert game_state["place"] == "dunes"
assert game_state["no_progress"] == 0

print("PASSED")


# --------------------------------
# Test 2: Clue discovery
# --------------------------------

print("\nTEST 2: Clue discovery")

node = get_node(nodes, "clue")

changes = execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

print("Changes:", changes)

assert "dunes" in game_state["clues"]

print("PASSED")


# --------------------------------
# Test 3: Duplicate clue
# --------------------------------

print("\nTEST 3: Duplicate clue")

execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

assert game_state["clues"].count("dunes") == 1

print("PASSED")


# --------------------------------
# Test 4: Decoration collection
# --------------------------------

print("\nTEST 4: Decoration collection")

game_state["decoration"] = "little sticks"

node = get_node(nodes, "decoration_found")

changes = execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

print("Changes:", changes)

assert "little sticks" in game_state["decorations"]
assert game_state["decoration"] == ""

print("PASSED")


# --------------------------------
# Test 5: Duplicate decoration
# --------------------------------

print("\nTEST 5: Duplicate decoration")

game_state["decoration"] = "little sticks"

execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

assert game_state["decorations"].count(
    "little sticks"
) == 1

print("PASSED")


# --------------------------------
# Test 6: Culprit discovery
# --------------------------------

print("\nTEST 6: Culprit discovery")

node = get_node(nodes, "discovery")

changes = execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

print("Changes:", changes)

assert game_state["culprit_found"] is True

print("PASSED")


# --------------------------------
# Test 7: Format decoration list
# --------------------------------

print("\nTEST 7: Format decoration list")

game_state["decorations"] = [
    "little sticks",
    "smooth pebbles",
    "driftwood"
]

node = get_node(nodes, "three_decorations")

changes = execute_run_block(
    node["run"],
    game_state,
    places,
    player_name
)

print("Changes:", changes)

assert game_state["decoration_list"] == (
    "little sticks, smooth pebbles and driftwood"
)

print("PASSED")


# --------------------------------
# Test 8: Failed execution rollback
# --------------------------------

print("\nTEST 8: Failed execution rollback")

original_place = game_state["place"]

try:

    execute_run_block(
        'place = "water"\nresult = 10 / 0',
        game_state,
        places,
        player_name
    )

except RuntimeError:

    assert game_state["place"] == original_place

    print("PASSED")

else:

    raise AssertionError(
        "Expected script execution to fail."
    )


# --------------------------------
# Test 9: Temporary variables
# --------------------------------

print("\nTEST 9: Temporary variables")

execute_run_block(
    "temporary_variable = 123",
    game_state,
    places,
    player_name
)

assert "temporary_variable" not in game_state

print("PASSED")


print("\nAll run block tests passed!")

# --------------------------------
# Test 10: Condition is true
# --------------------------------

print("\nTEST 10: Condition is true")

node = get_node(nodes, "decoration_next")

game_state["decorations"] = [
    "little sticks"
]

result = evaluate_condition(
    node["if"],
    game_state,
    places,
    player_name
)

print("Condition:", node["if"])
print("Result:", result)

assert result is True

print("PASSED")


# --------------------------------
# Test 11: Condition is false
# --------------------------------

print("\nTEST 11: Condition is false")

game_state["decorations"] = [
    "little sticks",
    "smooth pebbles",
    "driftwood"
]

result = evaluate_condition(
    node["if"],
    game_state,
    places,
    player_name
)

print("Condition:", node["if"])
print("Result:", result)

assert result is False

print("PASSED")


# --------------------------------
# Test 12: Node without condition
# --------------------------------

print("\nTEST 12: Node without condition")

node = get_node(nodes, "to_dunes")

result = evaluate_condition(
    node.get("if"),
    game_state,
    places,
    player_name
)

assert result is True

print("PASSED")


# --------------------------------
# Test 13: Compound condition
# --------------------------------

print("\nTEST 13: Compound condition")

game_state["culprit_found"] = True

result = evaluate_condition(
    "culprit_found and len(decorations) >= 3",
    game_state,
    places,
    player_name
)

assert result is True

print("PASSED")


# --------------------------------
# Test 14: Invalid condition
# --------------------------------

print("\nTEST 14: Invalid condition")

try:

    evaluate_condition(
        "undefined_variable > 5",
        game_state,
        places,
        player_name
    )

except RuntimeError:

    print("PASSED")

else:

    raise AssertionError(
        "Invalid condition was accepted."
    )


# --------------------------------
# Test 15: Literal boolean conditions
# --------------------------------

print("\nTEST 15: Literal boolean conditions")

assert evaluate_condition(
    True,
    game_state,
    places,
    player_name
) is True

assert evaluate_condition(
    False,
    game_state,
    places,
    player_name
) is False

print("PASSED")


print("\nAll condition tests passed!")
print("All 15 script executor tests passed!")