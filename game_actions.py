from copy import deepcopy


def create_initial_game_state(main):
    """Initialize game state using the episode's context definitions."""

    game_state = {}

    context = main.get("context", {})

    for key, definition in context.items():
        if isinstance(definition, dict) and "default" in definition:
            game_state[key] = deepcopy(definition["default"])

    return game_state

def initialize_span_context(game_state, span):
    """Initialize additional context defined by a span."""

    context = span.get("context", {})

    for key, definition in context.items():

        if isinstance(definition, dict) and "default" in definition:

            if key not in game_state:
                game_state[key] = deepcopy(definition["default"])