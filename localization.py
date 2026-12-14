import re


CHARACTER_NAMES = {
    "pompon": {
        "fr": "Pompon LeMousse",
        "us": "Gus Grapefruit",
        "fr_short": "Pompon",
        "us_short": "Gus"
    },
    "yanis": {
        "fr": "Yanis le Maïs",
        "us": "Corey the Corn",
        "fr_short": "Yanis",
        "us_short": "Corey"
    },
    "grognon": {
        "fr": "Grognon l'Oignon",
        "us": "Grumble the Onion",
        "fr_short": "Grognon",
        "us_short": "Grumble"
    },
    "mangue": {
        "fr": "Madame Mangue",
        "us": "Mrs Mango",
        "fr_short": "Mangue",
        "us_short": "Mango"
    },
    "bruno": {
        "fr": "Bruno Lartichaut",
        "us": "Artie the Artichoke",
        "fr_short": "Bruno",
        "us_short": "Artie"
    },
    "ambroise": {
        "fr": "Ambroise Framboise",
        "us": "Larry Raspberry",
        "fr_short": "Ambroise",
        "us_short": "Larry"
    },
    "mayor": {
        "fr": "Thomas Tomate",
        "us": "Thomas Tomate",
        "fr_short": "Thomas",
        "us_short": "Thomas"
    }
}


def replace_names(text, replacements):
    """Replace character names without matching partial words."""

    if not text or not replacements:
        return text

    lookup = {
        original.casefold(): replacement
        for original, replacement in replacements.items()
    }

    names = sorted(
        replacements,
        key=len,
        reverse=True
    )

    pattern = (
        r"\b(?:"
        + "|".join(re.escape(name) for name in names)
        + r")\b"
    )

    return re.sub(
        pattern,
        lambda match: lookup[match.group().casefold()],
        text,
        flags=re.IGNORECASE
    )


def localize_text(text, locale):
    """Convert original character names for display."""

    if locale != "us":
        return text

    replacements = {}

    for names in CHARACTER_NAMES.values():

        replacements[names["fr"]] = names["us"]

        replacements[names["fr_short"]] = (
            names["us_short"]
        )

    return replace_names(text, replacements)


def normalize_player_input(text):
    """Convert adapted names to original engine names."""

    replacements = {}

    for names in CHARACTER_NAMES.values():

        replacements[names["us"]] = names["fr"]

        replacements[names["us_short"]] = (
            names["fr_short"]
        )

    return replace_names(text, replacements)


def get_character_display_name(character_id, locale):
    """Return a character's localized display name."""

    character_id = character_id.lower()

    if character_id in CHARACTER_NAMES:
        return CHARACTER_NAMES[character_id][locale]

    return character_id.title()