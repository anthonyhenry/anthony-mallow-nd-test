import yaml

from episode_loader import (
    YAML12SafeLoader,
    load_episode
)


# Test boolean interpretation.
sample = """
on:
  entry: example
off: example
take_turn: true
interruptible: false
"""

result = yaml.load(
    sample,
    Loader=YAML12SafeLoader
)

assert "on" in result
assert "off" in result
assert result["take_turn"] is True
assert result["interruptible"] is False

print("Boolean interpretation: PASSED")


# Test the actual episode files.
episode = load_episode()

beach_span = episode["spans"]["02_beach.yaml"]

loop_node = next(
    node
    for node in beach_span["nodes"]
    if node["id"] == "loop"
)

assert "on" in loop_node
assert "entry" in loop_node["on"]
assert "reply" in loop_node["on"]

print("Episode hook loading: PASSED")

print("\nAll YAML loader tests passed!")