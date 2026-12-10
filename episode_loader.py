import os
import json
import yaml


# Find the episode folder
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
EPISODE_DIR = os.path.join(ROOT_DIR, "episode")


def load_yaml(path):
    """Load a YAML file and return its contents."""
    with open(path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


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