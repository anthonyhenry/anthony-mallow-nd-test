from episode_loader import load_episode

from engine import (
    build_node_registry,
    build_span_registry
)

from game_actions import (
    create_initial_game_state,
    initialize_span_context
)

from node_runner import (
    run_until_input,
    execute_automatic_turn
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

episode_prompt = main.get("prompt", "")

character_prompts = {
    character["id"]: character.get("prompt", "")
    for character in main.get("characters", [])
}


def fresh_state():

    game_state = create_initial_game_state(main)

    initialize_span_context(
        game_state,
        span_registry["beach"]
    )

    return game_state


# A fake model response for testing.
def fake_response(messages):

    assert messages[0]["role"] == "system"

    assert "Automatic turn" in (
        messages[-1]["content"]
    )

    return (
        '<character name="narrator"/> '
        '[cheerful] You arrive at the dunes! '
        '<character name="pompon"/> '
        '[proud] Look at my magnificent castle! '
        '<character name="narrator"/> '
        '[curious] What would you like to investigate? '
        '<transition outcome="SUCCESS"/>'
    )


# --------------------------------
# Test 1: Automatic arrival
# --------------------------------

print("\nTEST 1: Automatic arrival")

game_state = fresh_state()

movement_result = run_until_input(
    nodes,
    span_registry,
    "beach",
    "to_dunes",
    game_state,
    places,
    player_name
)

assert game_state["place"] == "dunes"

assert movement_result["status"] == (
    "automatic_turn"
)

conversation_history = [
    {
        "role": "user",
        "content": "Let's go to the dunes!"
    }
]

result = execute_automatic_turn(
    nodes,
    span_registry,
    movement_result["current_span"],
    movement_result["current_node"],
    game_state,
    places,
    player_name,
    episode_prompt,
    character_prompts,
    conversation_history,
    fake_response
)

assert result["status"] == "waiting_for_input"
assert result["current_node"] == "loop"
assert game_state["place"] == "dunes"
assert len(result["messages"]) == 3

print("PASSED")


# --------------------------------
# Test 2: Character dialogue
# --------------------------------

print("\nTEST 2: Character dialogue")

speakers = [
    message["speaker"]
    for message in result["messages"]
]

assert speakers == [
    "narrator",
    "pompon",
    "narrator"
]

print("PASSED")


# --------------------------------
# Test 3: Dynamic prompt resolution
# --------------------------------

print("\nTEST 3: Dynamic prompt resolution")

assert "${" not in result["system_prompt"]

assert places["dunes"]["name"] in (
    result["system_prompt"]
)

print("PASSED")


# --------------------------------
# Test 4: Conversation history isolation
# --------------------------------

print("\nTEST 4: Conversation history isolation")

assert len(conversation_history) == 1

assert conversation_history[0]["content"] == (
    "Let's go to the dunes!"
)

print("PASSED")


# --------------------------------
# Test 5: Execution log
# --------------------------------

print("\nTEST 5: Execution log")

assert result["execution_log"][0]["action"] == (
    "automatic_generation"
)

assert result["execution_log"][0]["node"] == (
    "arrival"
)

assert result["execution_log"][-1]["node"] == (
    "loop"
)

print("PASSED")


# --------------------------------
# Test 6: Reject non-automatic node
# --------------------------------

print("\nTEST 6: Reject non-automatic node")

try:

    execute_automatic_turn(
        nodes,
        span_registry,
        "beach",
        "loop",
        game_state,
        places,
        player_name,
        episode_prompt,
        character_prompts,
        conversation_history,
        fake_response
    )

except ValueError:

    print("PASSED")

else:

    raise AssertionError(
        "Non-automatic node was accepted."
    )


# --------------------------------
# Test 7: Reject invalid outcomes
# --------------------------------

print("\nTEST 7: Reject invalid outcomes")


def invalid_response(messages):

    return (
        '<character name="narrator"/> '
        '[cheerful] You arrive at the dunes! '
        '<transition outcome="RESCUE"/>'
    )


try:

    execute_automatic_turn(
        nodes,
        span_registry,
        "beach",
        "arrival",
        game_state,
        places,
        player_name,
        episode_prompt,
        character_prompts,
        conversation_history,
        invalid_response
    )

except ValueError:

    print("PASSED")

else:

    raise AssertionError(
        "Invalid automatic outcome was accepted."
    )


print("\nAll 7 automatic turn tests passed!")