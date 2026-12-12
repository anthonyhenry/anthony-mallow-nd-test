from episode_loader import load_episode

from game_actions import (
    create_initial_game_state,
    initialize_span_context,
    build_context_registry,
    apply_context_updates,
    convert_context_value
)

from engine import (
    build_node_registry,
    get_node
)


episode = load_episode()

main = episode["main"]
beach_span = episode["spans"]["02_beach.yaml"]

game_state = create_initial_game_state(main)

initialize_span_context(
    game_state,
    beach_span
)

context_registry = build_context_registry(
    main,
    beach_span
)

nodes = build_node_registry(
    episode["spans"]
)

loop_node = get_node(nodes, "loop")


# --------------------------------
# Test 1: Valid context update
# --------------------------------

print("\nTEST 1: Valid context update")

result = apply_context_updates(
    game_state,
    loop_node,
    context_registry,
    {"decoration": "colorful wooden spoons"}
)

print(result)

assert game_state["decoration"] == (
    "colorful wooden spoons"
)

assert result["rejected"] == {}

print("PASSED")


# --------------------------------
# Test 2: Unauthorized context update
# --------------------------------

print("\nTEST 2: Unauthorized context update")

result = apply_context_updates(
    game_state,
    loop_node,
    context_registry,
    {"culprit_found": "true"}
)

print(result)

assert game_state["culprit_found"] is False
assert "culprit_found" in result["rejected"]

print("PASSED")


# --------------------------------
# Test 3: Undefined context update
# --------------------------------

print("\nTEST 3: Undefined context update")

result = apply_context_updates(
    game_state,
    loop_node,
    context_registry,
    {"invented_variable": "hello"}
)

print(result)

assert "invented_variable" not in game_state
assert "invented_variable" in result["rejected"]

print("PASSED")


# --------------------------------
# Test 4: Data type conversion
# --------------------------------

print("\nTEST 4: Data type conversion")

assert convert_context_value("5", "int") == 5

assert convert_context_value(
    "false",
    "bool"
) is False

assert convert_context_value(
    "true",
    "bool"
) is True

assert convert_context_value(
    '["pebbles", "driftwood"]',
    "list[str]"
) == ["pebbles", "driftwood"]

print("PASSED")


# --------------------------------
# Test 5: Invalid data type
# --------------------------------

print("\nTEST 5: Invalid data type")

try:

    convert_context_value("hello", "int")

except ValueError:

    print("PASSED")

else:

    raise AssertionError(
        "Invalid integer was accepted."
    )


# --------------------------------
# Test 6: Mixed valid and invalid updates
# --------------------------------

print("\nTEST 6: Mixed context updates")

result = apply_context_updates(
    game_state,
    loop_node,
    context_registry,
    {
        "decoration": "chocolate chips",
        "culprit_found": "true"
    }
)

assert result["applied"] == {}

assert game_state["decoration"] == (
    "colorful wooden spoons"
)

assert game_state["culprit_found"] is False

print("PASSED")

print("\nAll context update tests passed!")