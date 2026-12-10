
import streamlit as st
from episode_loader import load_episode


st.set_page_config(page_title="Agatha Kiwi - Local Test", layout="wide")

st.title("Agatha Kiwi - Local Test")
st.write("Episode file loader test")


try:
    episode = load_episode()

    main = episode["main"]
    places = episode["places"]
    spans = episode["spans"]

    st.success("Episode files loaded successfully!")

    # Show basic episode information
    st.header("Episode")
    st.write("Name:", main.get("name", "Not specified"))
    st.write("Slug:", main.get("slug", "Not specified"))

    # Show characters
    st.header("Characters")

    characters = main.get("characters", [])

    for character in characters:
        if isinstance(character, dict):
            character_id = character.get("id", "Unknown")
            st.write(f"**{character_id}**")

            # Show a shortened version of the character prompt
            prompt = character.get("prompt", "")
            st.caption(prompt[:200] + "..." if len(prompt) > 200 else prompt)


    # Show locations
    st.header("Places")
    for place_id, place in places.items():
        st.write(f"**{place_id}**")

        if isinstance(place, dict):
            st.write(place.get("name", "Name not specified"))

    
    # Show span files
    st.header("Span files")

    for filename, span in spans.items():
        st.subheader(filename)

        nodes = span.get("nodes", [])

        if isinstance(nodes, list):
            for node in nodes:
                if isinstance(node, dict):
                    node_id = node.get("id", "Unknown")
                    st.write(f"**Node: {node_id}**")

                    if "next" in node:
                        st.caption(f"Next: {node['next']}")

                    if "say" in node:
                        st.text(node["say"][:200] + "...")

                else:
                    st.write(node)

        elif isinstance(nodes, dict):
            for node_id in nodes:
                st.write(f"**Node: {node_id}**")


except Exception as error:
    st.error(f"Something went wrong while loading the episode: {error}")
    st.exception(error)