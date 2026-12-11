import streamlit as st
import json
from dotenv import load_dotenv

from episode_loader import load_episode
from llm_client import get_llm_response
from game_actions import create_initial_game_state
from engine import (
    parse_archie_say,
    clean_dialogue,
    build_node_registry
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

    # Set the player's name
    player_name = "Anthony"

    # Retrieve the episode-wide instructions
    episode_prompt = main.get("prompt", "")

    # Replace the player name placeholder
    episode_prompt = episode_prompt.replace(
        "${player_name}",
        player_name
    )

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

narrator_prompt = character_prompts.get("narrator", "")

opening_node = nodes.get("opening")

if opening_node is None:
    st.error("Couldn't find the opening node.")
    st.stop()

if st.sidebar.button("Restart Adventure"):
    st.session_state.clear()
    st.rerun()

# --------------------------------
# Initialize conversation
# --------------------------------

if "game_state" not in st.session_state:
    st.session_state.game_state = create_initial_game_state(main)

if "current_node" not in st.session_state:
    st.session_state.current_node = "opening"

if "messages" not in st.session_state:
    st.session_state.messages = []

    opening_dialogue = parse_archie_say(
        opening_node.get("say", ""),
        player_name=player_name
    )

    for message in opening_dialogue:
        st.session_state.messages.append({
            "role": "assistant",
            "speaker": message["speaker"],
            "content": message["content"]
        })


with st.expander("Engine Debug"):
    st.write("Current Node:", st.session_state.current_node)

    st.write("Game State:")
    st.json(st.session_state.game_state)

    st.write("Available Nodes:")
    st.write(list(nodes.keys()))

    st.write("Raw YAML Context:")
    st.json(main.get("context", {}))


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

    # Construct the system prompt.    
    system_prompt = f"""
    EPISODE-WIDE INSTRUCTIONS

    {episode_prompt}


    CURRENT SPEAKING CHARACTER

    You are currently playing the narrator.

    Follow these character-specific instructions:
    {narrator_prompt}


    PLACE SHEET

    The following JSON contains the authoritative facts about the episode's locations, characters, clues, and available activities.

    Only use information contained in this place sheet. Do not invent additional story facts.

    {json.dumps(places, indent=2, ensure_ascii=False)}


    ADDITIONAL INTERACTION RULES

    - Ask no more than ONE question in each response.
    - Ask only simple, direct questions.
    - Never ask rhetorical questions.
    - Keep responses short, ideally one to three sentences.
    - Do not use Markdown, lists, or explanations outside the fiction.
    - Do not invent locations, characters, clues, or story facts.
    - Do not decide where the child goes next.
    - Let the child make decisions and solve problems.


    CURRENT SITUATION

    The child has just heard the opening scene at Cocobanana Beach.
    They have decided to investigate the missing shells.

    Respond naturally to the child's latest message.
    """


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
                f"{message.get('speaker', 'Narrator')}: "
                f"{message['content']}"
            )
        else:
            content = message["content"]

        groq_messages.append({
            "role": message["role"],
            "content": content
        })

    # Generate the narrator's response.
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):

            try:
                response = get_llm_response(groq_messages)

                response = clean_dialogue(response)

                st.caption("Narrator")
                st.write(response)

                st.session_state.messages.append({
                    "role": "assistant",
                    "speaker": "narrator",
                    "content": response
                })

            except Exception as error:
                st.error(f"Groq encountered an error: {error}")