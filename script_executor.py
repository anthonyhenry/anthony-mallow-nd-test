from copy import deepcopy

from context_resolver import build_expression_context


ALLOWED_BUILTINS = {
    "len": len,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "list": list,
    "dict": dict,
    "set": set,
    "tuple": tuple,
    "any": any,
    "all": all,
    "min": min,
    "max": max,
    "sum": sum,
    "range": range,
    "sorted": sorted,
    "enumerate": enumerate,
    "zip": zip,
    "abs": abs,
    "round": round
}


def build_script_scope(
    game_state,
    places,
    player_name
):
    """Build the variables available to episode scripts."""

    scope = build_expression_context(
        game_state,
        places,
        player_name
    )

    scope["__builtins__"] = ALLOWED_BUILTINS.copy()

    return scope

def execute_run_block(
    code,
    game_state,
    places,
    player_name
):
    """Execute trusted episode code and update game state."""

    if not code or not code.strip():
        return {}

    # Build an isolated copy of the current context.
    scope = build_script_scope(
        game_state,
        places,
        player_name
    )

    # Execute the Python instructions.
    try:

        exec(
            code,
            scope
        )

    except Exception as error:

        raise RuntimeError(
            f"Could not execute run block:\n"
            f"{code}\n\n"
            f"{error}"
        ) from error

    # Identify changes to existing game state variables.
    changes = {}

    for key in game_state:

        if key in scope:

            if scope[key] != game_state[key]:

                changes[key] = deepcopy(
                    scope[key]
                )

    # Commit the changes.
    game_state.update(changes)

    return changes

def evaluate_condition(
    condition,
    game_state,
    places,
    player_name
):
    """Evaluate a trusted episode node condition."""

    # Nodes without conditions are always eligible.
    if condition is None:
        return True

    # YAML may contain a literal boolean.
    if isinstance(condition, bool):
        return condition

    if not isinstance(condition, str):
        raise ValueError(
            "Node condition must be a string or boolean."
        )

    scope = build_script_scope(
        game_state,
        places,
        player_name
    )

    try:

        result = eval(
            condition,
            scope
        )

        return bool(result)

    except Exception as error:

        raise RuntimeError(
            f"Could not evaluate condition:\n"
            f"{condition}\n\n"
            f"{error}"
        ) from error

def execute_hook(
    code,
    game_state,
    places,
    player_name,
    last_player_message=""
):
    """Execute a trusted episode hook."""

    result = {
        "changes": {},
        "transition": None,
        "instructions": [],
        "generate": False
    }

    if not code or not code.strip():
        return result

    # ----------------------------
    # Engine helper functions
    # ----------------------------

    def get_last_player_message():
        return last_player_message

    def trigger_transition(outcome):

        if not isinstance(outcome, str):
            raise ValueError(
                "Transition outcome must be a string."
            )

        if result["transition"] is not None:
            raise ValueError(
                "Multiple hook transitions requested."
            )

        result["transition"] = outcome

    def add_instructions(instructions):

        if not isinstance(instructions, str):
            raise ValueError(
                "Instructions must be a string."
            )

        result["instructions"].append(
            instructions
        )

    def generate():
        result["generate"] = True

    # ----------------------------
    # Build the execution scope
    # ----------------------------

    scope = build_script_scope(
        game_state,
        places,
        player_name
    )

    scope.update({
        "get_last_player_message": (
            get_last_player_message
        ),
        "trigger_transition": trigger_transition,
        "add_instructions": add_instructions,
        "generate": generate
    })

    # ----------------------------
    # Execute the hook
    # ----------------------------

    try:

        exec(code, scope)

    except Exception as error:

        raise RuntimeError(
            f"Could not execute hook:\n"
            f"{code}\n\n"
            f"{error}"
        ) from error

    # ----------------------------
    # Collect state changes
    # ----------------------------

    for key in game_state:

        if key in scope:

            if scope[key] != game_state[key]:

                result["changes"][key] = (
                    deepcopy(scope[key])
                )

    # A forced transition takes priority
    # over model generation.
    if result["transition"] is not None:
        result["generate"] = False

    game_state.update(
        result["changes"]
    )

    return result