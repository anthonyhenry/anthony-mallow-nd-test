import os
import json
import re
import yaml


# Find the episode folder
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
EPISODE_DIR = os.path.join(ROOT_DIR, "episode")


class YAML12SafeLoader(yaml.SafeLoader):
    pass


# Remove YAML 1.1 boolean interpretation.
YAML12SafeLoader.yaml_implicit_resolvers = {
    key: [
        (tag, regexp)
        for tag, regexp in resolvers
        if tag != "tag:yaml.org,2002:bool"
    ]
    for key, resolvers
    in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


# Only recognize true and false as booleans.
YAML12SafeLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(
        r"^(?:true|True|TRUE|false|False|FALSE)$"
    ),
    list("tTfF")
)


def load_yaml(path):

    with open(path, "r", encoding="utf-8") as file:

        return yaml.load(
            file,
            Loader=YAML12SafeLoader
        )


def load_json(path):
    """Load a JSON file and return its contents."""
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_episode():

    # Load the main configuration
    main_path = os.path.join(EPISODE_DIR, "main.yaml")
    main = load_yaml(main_path)

    # Load the place information
    places_path = os.path.join(EPISODE_DIR, "places.json")
    places = load_json(places_path)

    # Load all span files
    spans_dir = os.path.join(EPISODE_DIR, "spans")
    spans = {}

    for filename in sorted(os.listdir(spans_dir)):

        if filename.endswith((".yaml", ".yml")):

            path = os.path.join(spans_dir, filename)
            span = load_yaml(path)

            spans[filename] = span

    return {
        "main": main,
        "places": places,
        "spans": spans
    }