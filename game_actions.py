from copy import deepcopy


def create_initial_game_state(main):
    """Initialize game state using the episode's context definitions."""

    game_state = {}

    context = main.get("context", {})

    for key, definition in context.items():
        if isinstance(definition, dict) and "default" in definition:
            game_state[key] = deepcopy(definition["default"])

    return game_state