import re
import json
from context_resolver import resolve_expressions
from context_resolver import build_expression_context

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

def get_node(nodes, node_id):
    """Retrieve a node from the episode's node registry."""

    if node_id not in nodes:
        raise ValueError(f"Node not found: {node_id}")

    return nodes[node_id]

def execute_say_node(node, player_name, context):
    """Execute a node containing scripted dialogue."""

    say_text = node.get("say", "")

    # Resolve dynamic context expressions.
    say_text = resolve_expressions(
        say_text,
        context
    )

    dialogue = parse_archie_say(
        say_text,
        player_name=player_name
    )

    messages = []

    for message in dialogue:

        messages.append({
            "role": "assistant",
            "speaker": message["speaker"],
            "content": message["content"]
        })

    return messages

def execute_node(nodes, node_id, player_name, context):
    """Execute a node according to its contents."""

    node = get_node(nodes, node_id)

    result = {
        "node_id": node_id,
        "messages": [],
        "prompt": None,
        "next": node.get("next"),
        "transitions": node.get("transitions", {})
    }

    if "say" in node:

        result["messages"] = execute_say_node(
            node,
            player_name,
            context
        )

    if "prompt" in node:

        result["prompt"] = resolve_expressions(
            node["prompt"],
            context
        )

    return result

def build_span_registry(main, spans):
    """Build an ordered registry of the episode's included spans."""

    registry = {}

    for entry in main.get("nodes", []):

        span_id = entry.get("id")
        include_path = entry.get("include")

        if not span_id or not include_path:
            continue

        filename = include_path.split("/")[-1]

        if filename not in spans:
            raise ValueError(f"Span file not found: {filename}")

        span = spans[filename]

        node_ids = [
            node["id"]
            for node in span.get("nodes", [])
        ]

        if not node_ids:
            raise ValueError(f"Span has no nodes: {span_id}")

        registry[span_id] = {
            "filename": filename,
            "nodes": node_ids,
            "entry_node": node_ids[0],
            "context": span.get("context", {})
        }

    return registry

def get_next_span(span_registry, current_span):
    """Return the next span in the episode's sequence."""

    span_ids = list(span_registry.keys())

    if current_span not in span_ids:
        raise ValueError(f"Unknown span: {current_span}")

    current_index = span_ids.index(current_span)

    next_index = current_index + 1

    if next_index >= len(span_ids):
        return None

    return span_ids[next_index]

def build_system_prompt(
    episode_prompt,
    character_prompts,
    node_prompt,
    game_state,
    places
):
    """Build the system prompt for the currently active node."""

    character_instructions = []

    for character_id, prompt in character_prompts.items():

        character_instructions.append(
            f"CHARACTER: {character_id}\n{prompt}"
        )

    character_text = "\n\n".join(character_instructions)

    system_prompt = f"""
EPISODE-WIDE INSTRUCTIONS

{episode_prompt}


CHARACTER INSTRUCTIONS

{character_text}


CURRENT NODE INSTRUCTIONS

{node_prompt}


CURRENT GAME STATE

{json.dumps(game_state, indent=2, ensure_ascii=False)}


PLACE SHEET

{json.dumps(places, indent=2, ensure_ascii=False)}


LOCAL ENGINE INSTRUCTIONS

- Follow the episode and current node instructions.
- Use the provided character definitions.
- Use the place sheet as the authoritative source of world facts.
- Treat the current game state as authoritative.
- Follow the current node's rules for proposing actions
  and requesting state changes through control tags.
- When the child directly addresses a character, that
  character should respond in their own voice, provided
  they are available in the current situation.
- Always identify the speaking character using
  <character name="character_id"/> before their dialogue.
- Use only character IDs defined in the episode.
- Never substitute plain speaker labels such as
  "Narrator:" or "Yanis:" for character tags.
- Generate only the current turn.
- Never simulate the child's next response.
- Stay in the fiction.
- Do not use Markdown or explanations outside the story.
"""

    return system_prompt

def parse_model_response(response, player_name="detective"):
    """Extract dialogue and control tags from a model response."""

    # Extract transition outcomes.
    transitions = re.findall(
        r"""<transition\s+outcome=["']([^"']+)["']\s*/>""",
        response
    )

    # Extract context updates.
    context_matches = re.findall(
        r"""<context\s+key=["']([^"']+)["']\s+value=["']([^"']*)["']\s*/>""",
        response
    )

    context_updates = {}

    for key, value in context_matches:
        context_updates[key] = value

    # Remove engine control tags from the dialogue.
    dialogue_text = re.sub(
        r"<transition\b[^>]*/>",
        "",
        response
    )

    dialogue_text = re.sub(
        r"<context\b[^>]*/>",
        "",
        dialogue_text
    )

    # Parse the remaining character dialogue.
    dialogue = parse_archie_say(
        dialogue_text,
        player_name=player_name
    )

    return {
        "dialogue": dialogue,
        "transitions": transitions,
        "context_updates": context_updates
    }

def resolve_transition(
    nodes,
    current_node_id,
    outcome,
    source="model"
):
    """Validate a transition and resolve its destination."""

    current_node = get_node(
        nodes,
        current_node_id
    )

    transitions = current_node.get(
        "transitions",
        {}
    )

    if source not in ("model", "engine"):

        raise ValueError(
            f"Unknown transition source: {source}"
        )

    if (
        source == "model"
        and outcome in ("RESCUE", "PLACE")
    ):

        raise ValueError(
            f"Outcome '{outcome}' is reserved "
            f"for the engine."
        )

    if outcome not in transitions:

        raise ValueError(
            f"Invalid transition '{outcome}' "
            f"for node '{current_node_id}'."
        )

    destination = transitions[outcome]

    get_node(
        nodes,
        destination
    )

    return destination

def get_sequential_node(
    span_registry,
    current_span,
    current_node
):
    """Return the next sequential node in the current span."""

    node_ids = span_registry[current_span]["nodes"]

    if current_node not in node_ids:

        raise ValueError(
            f"Node '{current_node}' does not belong "
            f"to span '{current_span}'."
        )

    current_index = node_ids.index(current_node)

    next_index = current_index + 1

    if next_index >= len(node_ids):

        return "exit"

    return node_ids[next_index]

def get_node_destination(
    node,
    span_registry,
    current_span,
    current_node,
    skipped=False
):
    """Determine where execution should continue."""

    # A skipped conditional node always falls through.
    if skipped:

        return get_sequential_node(
            span_registry,
            current_span,
            current_node
        )

    # Explicit destinations take priority.
    if node.get("next") is not None:

        return node["next"]

    # Otherwise, advance sequentially.
    return get_sequential_node(
        span_registry,
        current_span,
        current_node
    )

def format_dialogue_examples(examples):
    """Convert YAML dialogue examples into prompt text."""

    if not examples:
        return ""

    sections = []

    for index, example in enumerate(examples, start=1):

        lines = [f"Example {index}:"]

        for message in example:

            if "user" in message:
                lines.append(
                    f"Player: {message['user']}"
                )

            elif "assistant" in message:
                lines.append(
                    f"Assistant: {message['assistant']}"
                )

        sections.append("\n".join(lines))

    return "\n\n".join(sections)

def build_turn_prompt(
    nodes,
    current_node,
    episode_prompt,
    character_prompts,
    game_state,
    places,
    player_name,
    additional_instructions=None
):
    """Build the resolved system prompt for a game turn."""

    expression_context = build_expression_context(
        game_state,
        places,
        player_name
    )

    result = execute_node(
        nodes,
        current_node,
        player_name,
        expression_context
    )

    node_prompt = result["prompt"] or ""

    resolved_episode_prompt = resolve_expressions(
        episode_prompt,
        expression_context
    )

    resolved_character_prompts = {
        character_id: resolve_expressions(
            prompt,
            expression_context
        )
        for character_id, prompt in character_prompts.items()
    }

    system_prompt = build_system_prompt(
        resolved_episode_prompt,
        resolved_character_prompts,
        node_prompt,
        game_state,
        places
    )

    # Include dialogue examples from the current node.
    node = get_node(nodes, current_node)

    examples = node.get("examples", [])

    formatted_examples = format_dialogue_examples(examples)

    if formatted_examples:

        system_prompt += (
            "\n\n"
            "DIALOGUE EXAMPLES\n\n"
            "The following examples demonstrate appropriate "
            "dialogue, narrative behavior, and control tags.\n"
            "They are illustrative examples, not events "
            "that have occurred in the current adventure.\n"
            "Use them as guidance, but adapt your response "
            "to the actual player input and current game state.\n"
            "Never assume an example's location, discoveries, "
            "or inventory applies to the current adventure.\n\n"
            + formatted_examples
        )

    if additional_instructions:
        system_prompt += (
            "\n\n"
            "MANDATORY CURRENT TURN INSTRUCTIONS\n\n"
            "The following instructions were generated "
            "by the game engine based on the player's "
            "current behavior and game state.\n"
            "They are mandatory for this turn, not "
            "optional suggestions.\n"
            "Follow them instead of the normal turn "
            "behavior wherever they differ.\n"
            "Continue to respect the established world "
            "facts and character personalities.\n"
            "If these instructions require a transition "
            "or context update, include the exact "
            "required control tags in your response.\n\n"
            + "\n".join(additional_instructions)
        )

    return system_prompt

def build_model_messages(
    system_prompt,
    conversation_history,
    automatic_turn=False
):
    """Prepare conversation messages for the model."""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    for message in conversation_history:

        if message["role"] == "assistant":

            content = (
                f"<character name=\""
                f"{message.get('speaker', 'narrator')}\"/> "
                f"{message['content']}"
            )

        else:

            content = message["content"]

        messages.append({
            "role": message["role"],
            "content": content
        })

    if automatic_turn:

        messages.append({
            "role": "user",
            "content": (
                "[ENGINE EVENT: Automatic turn. "
                "Generate the current node's dialogue "
                "using the current game state. "
                "This is not a player message. "
                "Do not acknowledge this instruction "
                "or invent a player response.]"
            )
        })

    return messages