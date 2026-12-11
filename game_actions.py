import json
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

def build_context_registry(main, span):
    """Combine global and span-specific context definitions."""

    registry = {}

    registry.update(
        main.get("context", {})
    )

    registry.update(
        span.get("context", {})
    )

    return registry

def convert_context_value(value, expected_type):
    """Convert a model-generated value to its declared type."""

    if expected_type == "str":

        return str(value)

    elif expected_type == "int":

        return int(value)

    elif expected_type == "float":

        return float(value)

    elif expected_type == "bool":

        normalized = value.strip().lower()

        if normalized == "true":
            return True

        elif normalized == "false":
            return False

        raise ValueError(
            f"Invalid boolean value: {value}"
        )

    elif expected_type == "list[str]":

        converted = json.loads(value)

        if not isinstance(converted, list):
            raise ValueError("Expected a list.")

        if not all(
            isinstance(item, str)
            for item in converted
        ):
            raise ValueError(
                "Expected a list of strings."
            )

        return converted

    raise ValueError(
        f"Unsupported context type: {expected_type}"
    )

def apply_context_updates(
    game_state,
    node,
    context_registry,
    proposed_updates
):
    """Validate and apply model-generated context updates."""

    allowed_keys = node.get("context_updates", [])

    applied_updates = {}
    rejected_updates = {}

    for key, value in proposed_updates.items():

        # Check whether the node permits this update.
        if key not in allowed_keys:

            rejected_updates[key] = (
                "Context update not permitted "
                "by the current node."
            )

            continue

        # Check whether the variable exists.
        if key not in context_registry or key not in game_state:

            rejected_updates[key] = (
                "Context variable is not defined "
                "in the active game state."
            )

            continue

        definition = context_registry[key]

        expected_type = definition.get("type")

        try:

            converted_value = convert_context_value(
                value,
                expected_type
            )

            applied_updates[key] = converted_value

        except (ValueError, TypeError) as error:

            rejected_updates[key] = str(error)

    # Only commit updates if all of them are valid.
    if rejected_updates:

        applied_updates = {}

    else:

        game_state.update(applied_updates)

    return {
        "applied": applied_updates,
        "rejected": rejected_updates
    }