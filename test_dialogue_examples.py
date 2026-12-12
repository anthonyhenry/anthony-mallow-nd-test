from engine import format_dialogue_examples


# Test 1: No examples.
assert format_dialogue_examples([]) == ""

print("Test 1 passed: Empty examples")


# Test 2: Single example.
examples = [
    [
        {"user": "Let's go see the mayor!"},
        {"assistant": '<transition outcome="STAGE"/>'}
    ]
]

result = format_dialogue_examples(examples)

assert "Example 1:" in result
assert "Player: Let's go see the mayor!" in result
assert '<transition outcome="STAGE"/>' in result

print("Test 2 passed: Single example")


# Test 3: Multiple examples.
examples = [
    [
        {"user": "Let's go to the dunes!"},
        {"assistant": '<transition outcome="DUNES"/>'}
    ],
    [
        {"user": "What happened this morning?"},
        {"assistant": '<transition outcome="CLUE"/>'}
    ]
]

result = format_dialogue_examples(examples)

assert "Example 1:" in result
assert "Example 2:" in result
assert '<transition outcome="DUNES"/>' in result
assert '<transition outcome="CLUE"/>' in result

print("Test 3 passed: Multiple examples")


# Test 4: Multi-turn conversation.
examples = [
    [
        {"user": "Hello!"},
        {"assistant": "Hello, detective!"},
        {"user": "Can you help me?"},
        {"assistant": "Of course!"}
    ]
]

result = format_dialogue_examples(examples)

assert result.count("Player:") == 2
assert result.count("Assistant:") == 2

print("Test 4 passed: Multi-turn example")


print("\nAll dialogue example tests passed!")