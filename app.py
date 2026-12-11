import streamlit as st
import json
import re
from dotenv import load_dotenv

from episode_loader import load_episode
from llm_client import get_llm_response
from game_actions import (
    create_initial_game_state,
    initialize_span_context,
    build_context_registry,
    apply_context_updates
)
from engine import (
    build_node_registry,
    get_node,
    execute_node,
    build_span_registry,
    get_next_span,
    build_system_prompt,
    parse_model_response,
    resolve_transition
)
from context_resolver import (
    build_expression_context,
    resolve_expressions
)


# Load environment variables from .env
load_dotenv()

st.set_page_config(
    page_title="Agatha Kiwi - Local Test",
    page_icon="🥝"
)

st.title("🥝 Agatha Kiwi")
st.caption("Local Archie-inspired prototype")


# --------------------------------
# Load episode
# --------------------------------

@st.cache_data
def get_episode():
    return load_episode()


try:
    episode = get_episode()
    main = episode["main"]
    characters = main.get("characters", [])
    spans = episode["spans"]
    places = episode["places"]
    nodes = build_node_registry(spans)
    span_registry = build_span_registry(main, spans)

    # Set the player's name
    player_name = "Anthony"

    # Retrieve the episode-wide instructions.
    episode_prompt = main.get("prompt", "")

except Exception as error:
    st.error(f"Couldn't load the episode: {error}")
    st.stop()


# --------------------------------
# Find characters and opening node
# --------------------------------

character_prompts = {
    character["id"]: character.get("prompt", "")
    for character in characters
    if isinstance(character, dict) and "id" in character
}

try:
    opening_node = get_node(nodes, "opening")

except ValueError as error:
    st.error(str(error))
    st.stop()

if st.sidebar.button("Restart Adventure"):
    st.session_state.clear()
    st.rerun()

# --------------------------------
# Initialize conversation
# --------------------------------

if "game_state" not in st.session_state:
    st.session_state.game_state = create_initial_game_state(main)

if "current_span" not in st.session_state:
    st.session_state.current_span = next(iter(span_registry))

    initialize_span_context(
        st.session_state.game_state,
        span_registry[st.session_state.current_span]
    )

if "current_node" not in st.session_state:
    st.session_state.current_node = span_registry[
        st.session_state.current_span
    ]["entry_node"]

if "messages" not in st.session_state:
    st.session_state.messages = []

    # Build the current expression context.
    expression_context = build_expression_context(
        st.session_state.game_state,
        places,
        player_name
    )

    result = execute_node(
        nodes,
        st.session_state.current_node,
        player_name,
        expression_context
    )

    st.session_state.messages.extend(
        result["messages"]
    )

    # Exit the current span if instructed.
    if result["next"] == "exit":

        next_span = get_next_span(
            span_registry,
            st.session_state.current_span
        )

        if next_span is not None:

            st.session_state.current_span = next_span

            initialize_span_context(
                st.session_state.game_state,
                span_registry[next_span]
            )

            st.session_state.current_node = span_registry[
                next_span
            ]["entry_node"]

# --------------------------------
# Engine Debug
# --------------------------------

with st.expander("Engine Debug"):

    st.write("Current Span:", st.session_state.current_span)

    st.write("Current Node:", st.session_state.current_node)

    st.write("Game State:")
    st.json(st.session_state.game_state)

    st.write("Available Spans:")
    st.write(list(span_registry.keys()))

    st.write("Available Nodes:")
    st.write(list(nodes.keys()))

    st.write("Current Node Definition:")
    st.json(get_node(
        nodes,
        st.session_state.current_node
    ))

    st.write("Raw YAML Context:")
    st.json(main.get("context", {}))

    st.write("Last System Prompt:")

    last_prompt = st.session_state.get(
        "last_system_prompt",
        ""
    )

    if last_prompt:

        if "${" in last_prompt:
            st.warning(
                "Possible unresolved expressions detected."
            )

        else:
            st.success(
                "All context expressions resolved."
            )

    st.code(
        st.session_state.get(
            "last_system_prompt",
            "No prompt generated yet."
        ),
        language="text"
    )

    st.write("Last Raw Model Response:")

    st.code(
        st.session_state.get(
            "last_raw_response",
            "No response generated yet."
        ),
        language="text"
    )

    st.write("Last Parsed Model Response:")

    st.json(
        st.session_state.get(
            "last_parsed_response",
            {}
        )
    )

    st.write(
        "Last Transition:",
        st.session_state.get("last_transition") or "None"
    )

    st.write(
        "Pending Node:",
        st.session_state.get("pending_node") or "None"
    )

    transition_error = st.session_state.get(
        "transition_error"
    )

    if transition_error:

        st.warning(transition_error)

    st.write("Last Context Updates:")

    st.json(
        st.session_state.get(
            "last_context_updates",
            {
                "applied": {},
                "rejected": {}
            }
        )
    )

# --------------------------------
# Display conversation
# --------------------------------

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        if message["role"] == "assistant":
            st.caption(message.get("speaker", "Narrator").title())

        st.write(message["content"])


# --------------------------------
# Handle player input
# --------------------------------

player_input = st.chat_input("What would you like to do?")

if player_input:

    # Display and save the player's message.
    st.session_state.messages.append({
        "role": "user",
        "content": player_input
    })

    with st.chat_message("user"):
        st.write(player_input)

    # Build the current expression context.
    expression_context = build_expression_context(
        st.session_state.game_state,
        places,
        player_name
    )

    # Execute the currently active prompt node.
    result = execute_node(
        nodes,
        st.session_state.current_node,
        player_name,
        expression_context
    )

    # Retrieve the resolved node prompt.
    node_prompt = result["prompt"] or ""

    # Resolve the episode-wide instructions.
    resolved_episode_prompt = resolve_expressions(
        episode_prompt,
        expression_context
    )

    # Resolve character instructions.
    resolved_character_prompts = {
        character_id: resolve_expressions(
            prompt,
            expression_context
        )
        for character_id, prompt in character_prompts.items()
    }

    # Construct the system prompt.
    system_prompt = build_system_prompt(
        resolved_episode_prompt,
        resolved_character_prompts,
        node_prompt,
        st.session_state.game_state,
        places
    )

    # Save the prompt for debugging.
    st.session_state.last_system_prompt = system_prompt

    # Prepare conversation history for Groq.
    groq_messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    for message in st.session_state.messages:

        if message["role"] == "assistant":
            content = (
                f"<character name=\"{message.get('speaker', 'narrator')}\"/> "
                f"{message['content']}"
            )
        else:
            content = message["content"]

        groq_messages.append({
            "role": message["role"],
            "content": content
        })

    # Generate the characters' responses.
    with st.spinner("Thinking..."):

        try:
            response = get_llm_response(groq_messages)

            # Save the original response for debugging.
            st.session_state.last_raw_response = response

            # Parse dialogue and engine control tags.
            parsed_response = parse_model_response(
                response,
                player_name=player_name
            )

            st.session_state.last_parsed_response = (
                parsed_response
            )

            # Reset transition debug information.
            st.session_state.last_transition = None
            st.session_state.pending_node = None
            st.session_state.transition_error = None

            st.session_state.last_context_updates = {
                "applied": {},
                "rejected": {}
            }

            transitions = parsed_response["transitions"]

            # Validate the requested transition.
            if len(transitions) == 1:

                outcome = transitions[0]

                st.session_state.last_transition = outcome

                try:

                    destination = resolve_transition(
                        nodes,
                        st.session_state.current_node,
                        outcome
                    )

                    st.session_state.pending_node = destination

                except ValueError as error:

                    st.session_state.transition_error = str(error)

            elif len(transitions) > 1:

                st.session_state.transition_error = (
                    "Multiple transitions were generated "
                    "in a single response."
                )

            # Retrieve proposed context updates.
            proposed_updates = (
                parsed_response["context_updates"]
            )

            # Apply context updates.
            if proposed_updates:

                if st.session_state.pending_node is not None:

                    current_node = get_node(
                        nodes,
                        st.session_state.current_node
                    )

                    active_span = span_registry[
                        st.session_state.current_span
                    ]

                    context_registry = build_context_registry(
                        main,
                        active_span
                    )

                    update_result = apply_context_updates(
                        st.session_state.game_state,
                        current_node,
                        context_registry,
                        proposed_updates
                    )

                    st.session_state.last_context_updates = (
                        update_result
                    )

                    if update_result["rejected"]:

                        st.session_state.pending_node = None

                        st.session_state.transition_error = (
                            "Transition cancelled because "
                            "context updates were rejected."
                        )

                else:

                    st.session_state.last_context_updates = {
                        "applied": {},
                        "rejected": {
                            key: "No valid accompanying transition."
                            for key in proposed_updates
                        }
                    }

            # Save each character's dialogue.
            for message in parsed_response["dialogue"]:

                st.session_state.messages.append({
                    "role": "assistant",
                    "speaker": message["speaker"],
                    "content": message["content"]
                })

            # Refresh the conversation and debug panel.
            st.rerun()

        except Exception as error:
            st.error(f"Response processing error: {error}")