from episode_loader import load_episode

from engine import (
    build_node_registry,
    build_span_registry,
    resolve_transition
)

from game_actions import (
    create_initial_game_state,
    initialize_span_context
)

from node_runner import (
    execute_node_hook,
    process_reply_hook,
    run_until_input
)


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

loop_node = nodes["loop"]


def fresh_state():

    game_state = create_initial_game_state(main)

    initialize_span_context(
        game_state,
        span_registry["beach"]
    )

    return game_state


def reply(game_state, message):

    return process_reply_hook(
        nodes,
        "loop",
        game_state,
        places,
        player_name,
        message
    )


# --------------------------------
# Test 1: Entry hook
# --------------------------------

print("\nTEST 1: Entry hook")

game_state = fresh_state()

hook_result = execute_node_hook(
    loop_node,
    "entry",
    game_state,
    places,
    player_name,
    "HELLO YANIS"
)

# Temporary debugging
print("Node keys:", list(loop_node.keys()))
print("Hooks:", loop_node.get("on", {}))
print("Hook result:", hook_result)
print("Actual last_message:", repr(game_state["last_message"]))

assert game_state["last_message"] == (
    "hello yanis"
)

print("PASSED")


# --------------------------------
# Test 2: Normal reply
# --------------------------------

print("\nTEST 2: Normal reply")

game_state = fresh_state()

result = reply(
    game_state,
    "Hello Yanis!"
)

assert game_state["beach_turns"] == 1
assert game_state["no_progress"] == 1
assert game_state["silences"] == 0
assert result["generate"] is True
assert result["transition"] is None

print("PASSED")


# --------------------------------
# Test 3: Code-controlled movement
# --------------------------------

print("\nTEST 3: Code-controlled movement")

game_state = fresh_state()

result = reply(
    game_state,
    "Let's go to the dunes!"
)

assert game_state["place"] == "dunes"
assert game_state["no_progress"] == 0
assert result["transition"] == "PLACE"
assert result["destination"] == "arrival"
assert result["generate"] is False

print("PASSED")


# --------------------------------
# Test 4: Three turns without progress
# --------------------------------

print("\nTEST 4: Adaptive hint")

game_state = fresh_state()

reply(game_state, "Hello!")
reply(game_state, "I like bananas.")

result = reply(
    game_state,
    "My favorite color is blue."
)

assert game_state["beach_turns"] == 3
assert game_state["no_progress"] == 0
assert result["generate"] is True
assert len(result["instructions"]) > 0

print("Instructions:", result["instructions"])

print("PASSED")


# --------------------------------
# Test 5: Single silence
# --------------------------------

print("\nTEST 5: Single silence")

game_state = fresh_state()

result = reply(
    game_state,
    ""
)

assert game_state["silences"] == 1
assert len(result["instructions"]) > 0

print("Instructions:", result["instructions"])

print("PASSED")


# --------------------------------
# Test 6: Three consecutive silences
# --------------------------------

print("\nTEST 6: Assisted action")

game_state = fresh_state()

reply(game_state, "")
reply(game_state, "")

result = reply(
    game_state,
    ""
)

assert game_state["silences"] == 0

assert any(
    "WITH them" in instruction
    for instruction in result["instructions"]
)

print("Instructions:", result["instructions"])

print("PASSED")


# --------------------------------
# Test 7: Silence counter reset
# --------------------------------

print("\nTEST 7: Silence counter reset")

game_state = fresh_state()

reply(game_state, "")
reply(game_state, "")

reply(
    game_state,
    "Hello Yanis!"
)

assert game_state["silences"] == 0

print("PASSED")


# --------------------------------
# Test 8: Forced rescue
# --------------------------------

print("\nTEST 8: Forced rescue")

game_state = fresh_state()

game_state["beach_turns"] = 15

result = reply(
    game_state,
    "Hello!"
)

assert game_state["beach_turns"] == 16
assert result["transition"] == "RESCUE"
assert result["destination"] == "rescue"
assert result["generate"] is False

print("PASSED")


# --------------------------------
# Test 9: Model cannot force rescue
# --------------------------------

print("\nTEST 9: Model transition restriction")

try:

    resolve_transition(
        nodes,
        "loop",
        "RESCUE"
    )

except ValueError:

    print("PASSED")

else:

    raise AssertionError(
        "Model was allowed to force rescue."
    )


# --------------------------------
# Test 10: Engine can force rescue
# --------------------------------

print("\nTEST 10: Engine transition permission")

destination = resolve_transition(
    nodes,
    "loop",
    "RESCUE",
    source="engine"
)

assert destination == "rescue"

print("PASSED")


# --------------------------------
# Test 11: Complete rescue sequence
# --------------------------------

print("\nTEST 11: Complete rescue sequence")

game_state = fresh_state()

game_state["beach_turns"] = 15

hook_result = reply(
    game_state,
    "I don't know."
)

runner_result = run_until_input(
    nodes,
    span_registry,
    "beach",
    hook_result["destination"],
    game_state,
    places,
    player_name
)

assert runner_result["status"] == "completed"

assert len(game_state["decorations"]) >= 3

assert len(runner_result["messages"]) > 0

print("PASSED")


# --------------------------------
# Test 12: Entry hook integration
# --------------------------------

print("\nTEST 12: Entry hook integration")

game_state = fresh_state()

runner_result = run_until_input(
    nodes,
    span_registry,
    "beach",
    "loop",
    game_state,
    places,
    player_name,
    last_player_message="Hello Yanis!"
)

assert game_state["last_message"] == (
    "hello yanis!"
)

assert any(
    entry["action"] == "entry_hook"
    for entry in runner_result["execution_log"]
)

print("PASSED")


print("\nAll 12 hook tests passed!")