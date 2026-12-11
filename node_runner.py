from engine import (
    get_node,
    get_next_span,
    get_node_destination,
    execute_node
)

from script_executor import (
    execute_run_block,
    evaluate_condition
)

from context_resolver import (
    build_expression_context
)

from game_actions import (
    initialize_span_context
)

from engine import (
    build_turn_prompt,
    build_model_messages,
    parse_model_response
)

from script_executor import execute_hook

from engine import resolve_transition

def run_until_input(
    nodes,
    span_registry,
    current_span,
    current_node,
    game_state,
    places,
    player_name,
    max_steps=100,
    last_player_message=""
):
    """Execute automatic nodes until interaction is required."""

    messages = []
    execution_log = []

    for step in range(max_steps):

        # --------------------------------
        # Handle span exits
        # --------------------------------

        if current_node == "exit":

            next_span = get_next_span(
                span_registry,
                current_span
            )

            if next_span is None:

                return {
                    "status": "completed",
                    "current_span": current_span,
                    "current_node": "exit",
                    "messages": messages,
                    "execution_log": execution_log
                }

            current_span = next_span

            initialize_span_context(
                game_state,
                span_registry[current_span]
            )

            current_node = span_registry[
                current_span
            ]["entry_node"]

            continue

        # --------------------------------
        # Retrieve the current node
        # --------------------------------

        if current_node not in span_registry[
            current_span
        ]["nodes"]:

            raise ValueError(
                f"Node '{current_node}' does not belong "
                f"to span '{current_span}'."
            )

        node = get_node(
            nodes,
            current_node
        )

        # --------------------------------
        # Evaluate the node's condition
        # --------------------------------

        should_execute = evaluate_condition(
            node.get("if"),
            game_state,
            places,
            player_name
        )

        if not should_execute:

            execution_log.append({
                "node": current_node,
                "action": "skipped"
            })

            current_node = get_node_destination(
                node,
                span_registry,
                current_span,
                current_node,
                skipped=True
            )

            continue

        # --------------------------------
        # Execute entry hook
        # --------------------------------

        if "entry" in node.get("on", {}):

            hook_result = execute_node_hook(
                node,
                "entry",
                game_state,
                places,
                player_name,
                last_player_message
            )

            execution_log.append({
                "node": current_node,
                "action": "entry_hook",
                "result": hook_result
            })

            if (
                hook_result["transition"] is not None
                or hook_result["generate"]
                or hook_result["instructions"]
            ):

                raise ValueError(
                    "Entry hook requested an action "
                    "not currently supported."
                )

        # --------------------------------
        # Execute Python run instructions
        # --------------------------------

        if "run" in node:

            changes = execute_run_block(
                node["run"],
                game_state,
                places,
                player_name
            )

            execution_log.append({
                "node": current_node,
                "action": "run",
                "changes": changes
            })

        # --------------------------------
        # Execute scripted dialogue
        # --------------------------------

        if "say" in node:

            expression_context = (
                build_expression_context(
                    game_state,
                    places,
                    player_name
                )
            )

            result = execute_node(
                nodes,
                current_node,
                player_name,
                expression_context
            )

            messages.extend(
                result["messages"]
            )

            execution_log.append({
                "node": current_node,
                "action": "say"
            })

        # --------------------------------
        # Handle prompt nodes
        # --------------------------------

        if "prompt" in node:

            if node.get("take_turn", False):

                status = "automatic_turn"

            else:

                status = "waiting_for_input"

            execution_log.append({
                "node": current_node,
                "action": status
            })

            return {
                "status": status,
                "current_span": current_span,
                "current_node": current_node,
                "messages": messages,
                "execution_log": execution_log
            }

        # --------------------------------
        # Advance to the next node
        # --------------------------------

        current_node = get_node_destination(
            node,
            span_registry,
            current_span,
            current_node
        )

    raise RuntimeError(
        f"Automatic node execution exceeded "
        f"{max_steps} steps."
    )

def execute_automatic_turn(
    nodes,
    span_registry,
    current_span,
    current_node,
    game_state,
    places,
    player_name,
    episode_prompt,
    character_prompts,
    conversation_history,
    generate_response
):
    """Generate dialogue for an automatic prompt node."""

    node = get_node(
        nodes,
        current_node
    )

    if not node.get("take_turn", False):

        raise ValueError(
            f"Node '{current_node}' is not "
            f"an automatic turn."
        )

    if "prompt" not in node:

        raise ValueError(
            f"Automatic node '{current_node}' "
            f"does not contain a prompt."
        )

    # Build the system prompt.
    system_prompt = build_turn_prompt(
        nodes,
        current_node,
        episode_prompt,
        character_prompts,
        game_state,
        places,
        player_name
    )

    # Prepare the model's conversation history.
    model_messages = build_model_messages(
        system_prompt,
        conversation_history,
        automatic_turn=True
    )

    # Generate the automatic dialogue.
    response = generate_response(
        model_messages
    )

    # Parse the generated response.
    parsed_response = parse_model_response(
        response,
        player_name=player_name
    )

    # Validate the automatic response.
    transitions = parsed_response["transitions"]

    if parsed_response["context_updates"]:

        raise ValueError(
            "Automatic context updates are not "
            "supported yet."
        )

    if transitions not in ([], ["SUCCESS"]):

        raise ValueError(
            f"Unexpected automatic turn outcomes: "
            f"{transitions}"
        )

    if not parsed_response["dialogue"]:

        raise ValueError(
            "Automatic turn produced no dialogue."
        )

    # Prepare the generated dialogue.
    messages = []

    for message in parsed_response["dialogue"]:

        messages.append({
            "role": "assistant",
            "speaker": message["speaker"],
            "content": message["content"]
        })

    # Determine the next destination.
    destination = get_node_destination(
        node,
        span_registry,
        current_span,
        current_node
    )

    # Resume automatic node execution.
    runner_result = run_until_input(
        nodes,
        span_registry,
        current_span,
        destination,
        game_state,
        places,
        player_name,
        last_player_message=get_last_player_message(
            conversation_history
        )
    )

    messages.extend(
        runner_result["messages"]
    )

    execution_log = [
        {
            "node": current_node,
            "action": "automatic_generation",
            "transitions": transitions,
            "destination": destination
        }
    ]

    execution_log.extend(
        runner_result["execution_log"]
    )

    return {
        "status": runner_result["status"],
        "current_span": runner_result["current_span"],
        "current_node": runner_result["current_node"],
        "messages": messages,
        "execution_log": execution_log,
        "system_prompt": system_prompt,
        "raw_response": response,
        "parsed_response": parsed_response
    }

def get_last_player_message(conversation_history):
    """Find the most recent actual player message."""

    for message in reversed(conversation_history):

        if message["role"] == "user":

            return message["content"]

    return ""


def execute_node_hook(
    node,
    hook_name,
    game_state,
    places,
    player_name,
    last_player_message=""
):
    """Execute a named hook from a node."""

    hooks = node.get("on", {})

    code = hooks.get(hook_name, "")

    return execute_hook(
        code,
        game_state,
        places,
        player_name,
        last_player_message
    )

def process_reply_hook(
    nodes,
    current_node,
    game_state,
    places,
    player_name,
    last_player_message
):
    """Process gameplay logic before model generation."""

    node = get_node(
        nodes,
        current_node
    )

    result = execute_node_hook(
        node,
        "reply",
        game_state,
        places,
        player_name,
        last_player_message
    )

    # Regular prompt nodes without a reply
    # hook should still generate dialogue.
    if "reply" not in node.get("on", {}):

        result["generate"] = True

    result["destination"] = None

    if result["transition"] is not None:

        result["destination"] = resolve_transition(
            nodes,
            current_node,
            result["transition"],
            source="engine"
        )

    return result