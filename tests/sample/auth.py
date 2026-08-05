"""Sample code for the code-explainer test fixture.

This is the 9-line login function referenced by references/quickstart-example.md.
It is intentionally tiny so the expected-output checker can assert structure
without brittleness.
"""

USERS = {"alice": "swordfish", "bob": "hunter2"}   # demo only; never hardcode in prod


def login(username, password):
    """Return a token if (username, password) is valid, else None."""
    if username not in USERS:
        return None
    if USERS[username] != password:
        return None
    return f"tok_{username}_{len(password)}"
