import streamlit as st
import os
import hmac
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
    resolve_transition,
    get_node_destination,
    build_turn_prompt,
    build_model_messages
)
from context_resolver import (
    build_expression_context,
    resolve_expressions
)
from node_runner import (
    run_until_input,
    execute_automatic_turn,
    process_reply_hook,
    get_last_player_message
)
from localization import (
    localize_text,
    normalize_player_input,
    get_character_display_name
)


# Load environment variables from .env
load_dotenv()


# ----------------------------
# Character Avatars
# ----------------------------

CHARACTER_AVATARS = {
    "narrator": "📖",
    "agatha": "🥝",
    "yanis": "🌽",
    "pompon": "🍊",
    "mayor": "🍅",
    "pascal": "🍉",
    "hannah": "🍌",
    "grognon": "🧅",
    "ambroise": "🍓",
    "mangue": "🥭",
    "bruno": "🥬",
    "user": "🕵️"
}


st.set_page_config(
    page_title="Agatha Kiwi - Local Test",
    page_icon="🥝"
)

st.title("🥝 Agatha Kiwi: The Case of the Missing Shells")
st.caption("A prototype by Anthony Hernandez")


# ----------------------------
# Password protection
# ----------------------------

def require_password():
    """Block access until the session is authenticated."""
    expected_password = os.getenv("APP_PASSWORD")
    if not expected_password:
        try:
            expected_password = st.secrets.get("APP_PASSWORD")
        except (FileNotFoundError, KeyError):
            expected_password = None

    if not expected_password:
        st.error("Access password is not configured. Please contact the app owner.")
        st.stop()

    if st.session_state.get("app_authenticated", False):
        return

    def check_password():
        entered = st.session_state.pop("access_password", "")
        st.session_state.app_authenticated = hmac.compare_digest(
            entered.encode("utf-8"), expected_password.encode("utf-8")
        )

    st.subheader("🔒 Design Test Access")
    st.write("Please enter the access password to continue.")
    with st.form("access_form"):
        st.text_input("Password", type="password", key="access_password")
        st.form_submit_button("Unlock experience", on_click=check_password)

    if st.session_state.get("app_authenticated") is False:
        st.error("Incorrect password. Please try again.")
    st.stop()


require_password()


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

# ----------------------------
# Adventure Settings
# ----------------------------

st.sidebar.header("Adventure Settings")

player_name = st.sidebar.text_input(
    "Player Name",
    value="Little Detective",
    key="player_name_setting",
    max_chars=40
).strip()

if not player_name:
    player_name = "Little Detective"

character_locale = st.sidebar.radio(
    "Character Names",
    options=["fr", "us"],
    format_func=lambda option: (
        "US Adaptation"
        if option == "us"
        else "Original French"
    ),
    key="character_name_setting"
)

if st.sidebar.button("Restart Adventure"):

    # Preserve application settings and API statistics.
    preserved_state = {
        key: st.session_state[key]
        for key in [
            "player_name_setting",
            "character_name_setting",
            "api_usage",
            "app_authenticated"
        ]
        if key in st.session_state
    }

    # Clear the current adventure.
    st.session_state.clear()

    # Restore application settings.
    for key, value in preserved_state.items():
        st.session_state[key] = value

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

    runner_result = run_until_input(
        nodes,
        span_registry,
        st.session_state.current_span,
        st.session_state.current_node,
        st.session_state.game_state,
        places,
        player_name
    )

    st.session_state.current_span = (
        runner_result["current_span"]
    )

    st.session_state.current_node = (
        runner_result["current_node"]
    )

    st.session_state.messages.extend(
        runner_result["messages"]
    )

    st.session_state.runner_status = (
        runner_result["status"]
    )

    st.session_state.last_execution_log = (
        runner_result["execution_log"]
    )

def process_automatic_turns(max_turns=10):
    """Process automatic turns until player input is required."""

    for turn in range(max_turns):

        if st.session_state.get(
            "runner_status"
        ) != "automatic_turn":

            return

        result = execute_automatic_turn(
            nodes,
            span_registry,
            st.session_state.current_span,
            st.session_state.current_node,
            st.session_state.game_state,
            places,
            player_name,
            episode_prompt,
            character_prompts,
            st.session_state.messages,
            get_llm_response
        )

        # Save generated dialogue.
        st.session_state.messages.extend(
            result["messages"]
        )

        # Update the engine's position.
        st.session_state.current_span = (
            result["current_span"]
        )

        st.session_state.current_node = (
            result["current_node"]
        )

        st.session_state.runner_status = (
            result["status"]
        )

        # Preserve automatic generation debug information.
        st.session_state.last_automatic_prompt = (
            result["system_prompt"]
        )

        st.session_state.last_automatic_response = (
            result["raw_response"]
        )

        st.session_state.last_automatic_parsed_response = (
            result["parsed_response"]
        )

        # Extend the existing execution log.
        st.session_state.last_execution_log = (
            st.session_state.get(
                "last_execution_log",
                []
            )
            + result["execution_log"]
        )

    if st.session_state.get(
        "runner_status"
    ) == "automatic_turn":

        raise RuntimeError(
            "Automatic turn limit exceeded."
        )

def execute_pending_transition():
    """Execute the pending transition and subsequent nodes."""

    if st.session_state.get("pending_node") is None:
        return

    runner_result = run_until_input(
        nodes,
        span_registry,
        st.session_state.current_span,
        st.session_state.pending_node,
        st.session_state.game_state,
        places,
        player_name,
        last_player_message=get_last_player_message(
            st.session_state.messages
        )
    )

    st.session_state.current_span = (
        runner_result["current_span"]
    )

    st.session_state.current_node = (
        runner_result["current_node"]
    )

    st.session_state.messages.extend(
        runner_result["messages"]
    )

    st.session_state.runner_status = (
        runner_result["status"]
    )

    st.session_state.last_execution_log = (
        st.session_state.get(
            "last_execution_log",
            []
        )
        + runner_result["execution_log"]
    )

    st.session_state.pending_node = None

    # Process any automatic prompt nodes.
    process_automatic_turns()

def process_model_response(response):
    """Parse and process a regular model response."""

    st.session_state.last_raw_response = response

    parsed_response = parse_model_response(
        response,
        player_name=player_name
    )

    st.session_state.last_parsed_response = (
        parsed_response
    )

    transitions = parsed_response["transitions"]

    # ----------------------------
    # Validate transitions
    # ----------------------------

    if len(transitions) == 1:

        outcome = transitions[0]

        st.session_state.last_transition = outcome

        try:

            destination = resolve_transition(
                nodes,
                st.session_state.current_node,
                outcome
            )

            st.session_state.pending_node = (
                destination
            )

        except ValueError as error:

            st.session_state.transition_error = (
                str(error)
            )

    elif len(transitions) > 1:

        st.session_state.transition_error = (
            "Multiple transitions were generated "
            "in a single response."
        )

    # ----------------------------
    # Apply context updates
    # ----------------------------

    proposed_updates = (
        parsed_response["context_updates"]
    )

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

    # ----------------------------
    # Save generated dialogue
    # ----------------------------

    for message in parsed_response["dialogue"]:

        st.session_state.messages.append({
            "role": "assistant",
            "speaker": message["speaker"],
            "content": message["content"]
        })

    # ----------------------------
    # Execute validated transition
    # ----------------------------

    execute_pending_transition()

def process_player_turn(player_input=None):
    """Process a player response or simulated silence."""

    # ----------------------------
    # Reset turn debug information
    # ----------------------------

    st.session_state.testing_notice = None
    st.session_state.last_transition = None
    st.session_state.pending_node = None
    st.session_state.transition_error = None

    st.session_state.last_context_updates = {
        "applied": {},
        "rejected": {}
    }

    st.session_state.last_execution_log = []

    st.session_state.last_system_prompt = ""
    st.session_state.last_raw_response = ""
    st.session_state.last_parsed_response = {}

    st.session_state.last_automatic_prompt = ""
    st.session_state.last_automatic_response = ""
    st.session_state.last_automatic_parsed_response = {}

    st.session_state.last_turn_was_silence = (
        player_input is None
    )

    # ----------------------------
    # Record the player's response
    # ----------------------------

    if player_input is not None:

        normalized_input = normalize_player_input(
            player_input
        )

        st.session_state.messages.append({
            "role": "user",
            "content": normalized_input,
            "display_content": player_input
        })

    # ----------------------------
    # Execute the reply hook
    # ----------------------------

    hook_result = process_reply_hook(
        nodes,
        st.session_state.current_node,
        st.session_state.game_state,
        places,
        player_name,
        get_last_player_message(
            st.session_state.messages
        )
    )

    st.session_state.last_hook_result = (
        hook_result
    )

    st.session_state.last_execution_log.append({
        "node": st.session_state.current_node,
        "action": "reply_hook",
        "result": hook_result
    })

    # ----------------------------
    # Handle forced transitions
    # ----------------------------

    if hook_result["destination"] is not None:

        st.session_state.last_transition = (
            hook_result["transition"]
        )

        st.session_state.pending_node = (
            hook_result["destination"]
        )

        execute_pending_transition()

        return

    # ----------------------------
    # Determine whether to generate
    # ----------------------------

    if not hook_result["generate"]:
        return

    # ----------------------------
    # Build the system prompt
    # ----------------------------

    system_prompt = build_turn_prompt(
        nodes,
        st.session_state.current_node,
        episode_prompt,
        character_prompts,
        st.session_state.game_state,
        places,
        player_name,
        additional_instructions=(
            hook_result["instructions"]
        )
    )

    st.session_state.last_system_prompt = (
        system_prompt
    )

    # ----------------------------
    # Prepare model messages
    # ----------------------------

    groq_messages = build_model_messages(
        system_prompt,
        st.session_state.messages
    )

    if player_input is None:

        groq_messages.append({
            "role": "user",
            "content": (
                "[ENGINE EVENT: The child has not "
                "responded. Follow the current turn "
                "guidance. Do not invent a player "
                "response or acknowledge this event.]"
            )
        })

    # ----------------------------
    # Generate and process dialogue
    # ----------------------------

    response = get_llm_response(
        groq_messages
    )

    process_model_response(response)

if st.sidebar.button(
    "Set Beach Turns to 15",
    disabled=(
        st.session_state.get("runner_status")
        != "waiting_for_input"
    ),
    help=(
        "Trigger the rescue sequence on the "
        "next player turn."
    )
):

    if "beach_turns" in st.session_state.game_state:

        st.session_state.game_state["beach_turns"] = 15

        st.session_state.testing_notice = (
            "Beach turns set to 15. "
            "The next player turn will trigger "
            "the rescue sequence."
        )

    if "beach_turns" in st.session_state.game_state:

        st.session_state.game_state["beach_turns"] = 15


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

    if st.session_state.current_node == "exit":

        st.write("Episode completed.")

    else:

        st.json(
            get_node(
                nodes,
                st.session_state.current_node
            )
        )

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

    st.write(
        "Runner Status:",
        st.session_state.get(
            "runner_status",
            "waiting_for_input"
        )
    )

    st.write("Last Execution Log:")

    st.json(
        st.session_state.get(
            "last_execution_log",
            []
        )
    )

    st.write("Last Automatic Turn Prompt:")

    st.code(
        st.session_state.get(
            "last_automatic_prompt",
            "No automatic turn generated yet."
        ),
        language="text"
    )

    st.write("Last Automatic Turn Response:")

    st.code(
        st.session_state.get(
            "last_automatic_response",
            "No automatic turn generated yet."
        ),
        language="text"
    )

    st.write("Last Parsed Automatic Response:")

    st.json(
        st.session_state.get(
            "last_automatic_parsed_response",
            {}
        )
    )

    st.write("Last Reply Hook Result:")

    st.json(
        st.session_state.get(
            "last_hook_result",
            {}
        )
    )

    st.write("Last Turn Was Silence:")

    st.write(
        st.session_state.get(
            "last_turn_was_silence",
            False
        )
    )

    st.write("Adaptive Gameplay Counters:")

    game_state = st.session_state.game_state

    counter_columns = st.columns(3)

    counter_columns[0].metric(
        "Beach Turns",
        game_state.get("beach_turns", 0)
    )

    counter_columns[1].metric(
        "No Progress",
        game_state.get("no_progress", 0)
    )

    counter_columns[2].metric(
        "Silences",
        game_state.get("silences", 0)
    )

    st.write("Additional Turn Instructions:")

    hook_result = st.session_state.get(
        "last_hook_result",
        {}
    )

    instructions = hook_result.get(
        "instructions",
        []
    )

    if instructions:

        for instruction in instructions:

            st.code(
                instruction,
                language="text"
            )

    else:

        st.caption(
            "No additional instructions this turn."
        )

# --------------------------------
# Display conversation
# --------------------------------

for message in st.session_state.messages:

    # Determine the character's avatar.
    if message["role"] == "assistant":

        character_id = message.get(
            "speaker",
            "narrator"
        )

        avatar = CHARACTER_AVATARS.get(
            character_id,
            "💬"
        )

    else:

        avatar = CHARACTER_AVATARS["user"]

    # Display the chat message.
    with st.chat_message(
        message["role"],
        avatar=avatar
    ):

        if message["role"] == "assistant":

            speaker = get_character_display_name(
                character_id,
                character_locale
            )

            st.caption(speaker)

            content = localize_text(
                message["content"],
                character_locale
            )

        else:

            content = message.get(
                "display_content",
                message["content"]
            )

        st.write(content)

if st.session_state.get("testing_notice"):
    st.info(
        st.session_state.testing_notice,
        icon="🧪"
    )

# --------------------------------
# Handle player input
# --------------------------------

runner_status = st.session_state.get(
    "runner_status",
    "waiting_for_input"
)

if runner_status == "completed":

    st.success("Adventure completed!")

elif runner_status == "automatic_turn":

    st.warning(
        "An automatic turn is awaiting completion."
    )

    if st.button("Retry Automatic Turn"):

        try:

            with st.spinner("Generating dialogue..."):

                process_automatic_turns()

            st.rerun()

        except Exception as error:

            st.error(
                f"Automatic turn error: {error}"
            )

simulate_silence = st.sidebar.button(
    "Simulate Silence",
    disabled=(
        runner_status != "waiting_for_input"
    ),
    help=(
        "Simulate the child not responding "
        "to the current question."
    )
)

player_input = st.chat_input(
    "What would you like to do?",
    disabled=runner_status in (
        "completed",
        "automatic_turn"
    )
)

if player_input:

    with st.chat_message(
        "user",
        avatar=CHARACTER_AVATARS["user"]
    ):
        st.write(player_input)

    with st.spinner("Thinking..."):

        try:

            process_player_turn(
                player_input
            )

            st.rerun()

        except Exception as error:

            st.error(
                f"Response processing error: {error}"
            )

elif simulate_silence:

    with st.spinner("Waiting for a response..."):

        try:

            process_player_turn()

            st.rerun()

        except Exception as error:

            st.error(
                f"Silence processing error: {error}"
            )