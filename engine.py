
import re


def parse_archie_say(say_text, player_name="detective"):
    """
    Convert Archie's say field into individual dialogue messages.

    Extracts character names and removes audio, voice-effect,
    and emotion markup.
    """

    # Replace player name variables.
    say_text = say_text.replace("${player_name}", player_name)

    # Remove complete pedalboard blocks and their contents.
    say_text = re.sub(
        r"<pedalboard\b[^>]*>.*?</pedalboard>",
        "",
        say_text,
        flags=re.DOTALL
    )

    # Remove audio tags.
    say_text = re.sub(r"<audio\b[^>]*/>", "", say_text)

    # Split the dialogue wherever a character tag appears.
    parts = re.split(
        r'(<character\s+name=["\'][^"\']+["\']\s*/>)',
        say_text
    )

    messages = []
    current_speaker = "narrator"

    for part in parts:

        # Check whether this part is a character tag.
        character_match = re.search(
            r'<character\s+name=["\']([^"\']+)["\']',
            part
        )

        if character_match:
            current_speaker = character_match.group(1)
            continue

        # Remove emotion labels such as [cheerful].
        dialogue = re.sub(r"\[[^\]]+\]", "", part)

        dialogue = dialogue.strip()

        if dialogue:
            messages.append({
                "speaker": current_speaker,
                "content": dialogue
            })

    return messages


def clean_dialogue(text):
    """Remove emotion tags from generated dialogue."""

    return re.sub(r"\[[^\]]+\]", "", text).strip()

def build_node_registry(spans):
    """Create a lookup dictionary containing all episode nodes."""

    registry = {}

    for filename, span in spans.items():
        for node in span.get("nodes", []):
            node_id = node.get("id")

            if not node_id:
                continue

            if node_id in registry:
                raise ValueError(f"Duplicate node ID: {node_id}")

            registry[node_id] = node

    return registry