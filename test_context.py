from context_resolver import (
    build_expression_context,
    resolve_expressions
)

from episode_loader import load_episode
from game_actions import create_initial_game_state


episode = load_episode()

game_state = create_initial_game_state(
    episode["main"]
)

places = episode["places"]

context = build_expression_context(
    game_state,
    places,
    "Anthony"
)

tests = [
    "Hello, ${player_name}!",
    "Current place: ${place}",
    "Location name: ${places[place]['name']}",
    "Treasures collected: ${len(decorations)}",
    'Decorations: ${", ".join(decorations) if decorations else "none"}',
    'Shells: ${"found" if culprit_found else "not found"}',
    '${", ".join([d for d in places[place]["decorations"] if d not in decorations])}'
]

for test in tests:

    print("Original:")
    print(test)

    print("Resolved:")
    print(resolve_expressions(test, context))

    print("-" * 40)

    from game_actions import initialize_span_context

beach_span = episode["spans"]["02_beach.yaml"]

initialize_span_context(
    game_state,
    beach_span
)

context = build_expression_context(
    game_state,
    places,
    "Anthony"
)

loop_node = next(
    node
    for node in beach_span["nodes"]
    if node["id"] == "loop"
)

resolved_prompt = resolve_expressions(
    loop_node["prompt"],
    context
)

print("\nFULL RESOLVED NODE PROMPT:\n")
print(resolved_prompt)

print("\nUnresolved expressions remaining:")
print("${" in resolved_prompt)