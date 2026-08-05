# Quickstart: worked example

A calibration target. Read this once before producing your first explanation so you know what
"good" looks like end-to-end. It shows a tiny real input and the **Standard**-tier output the
skill should produce for it.

For your real task, do not copy this verbatim — adapt its *shape* to the code in front of you.

---

## Input (the code being explained)

`sample/auth.py`:

```python
USERS = {"alice": "swordfish", "bob": "hunter2"}   # demo only; never hardcode in prod

def login(username, password):
    """Return a token if (username, password) is valid, else None."""
    if username not in USERS:
        return None
    if USERS[username] != password:
        return None
    return f"tok_{username}_{len(password)}"
```

A 9-line function. Standard tier is appropriate; Beginner would also be reasonable.

---

## Standard-tier output (what the skill should produce)

### Overview

`login()` checks a username/password pair against a hard-coded `USERS` dictionary and returns
a synthetic token string on success, or `None` on any failure. It is the entry point for the
demo's authentication — everything else in the module assumes this returned before doing work.

### Main flow

```mermaid
flowchart TD
    A([login user, pass]) --> B{user in USERS?}
    B -- no --> E([return None])
    B -- yes --> C{password matches?}
    C -- no --> E
    C -- yes --> D["build token tok_user_n"]
    D --> F([return token])
    style E fill:#fdd,stroke:#c00
    style F fill:#dfd,stroke:#0a0
```

Two failure paths collapse to the same `None` return, which is why the caller can't tell
*why* login failed — only that it did. That's deliberate (don't leak whether a username
exists), and it's worth calling out in the Edge cases section.

### Per-symbol breakdown

| Symbol                | Role                                          | Location        |
|-----------------------|-----------------------------------------------|-----------------|
| `USERS` (dict)        | Hard-coded credential store (demo only).      | `sample/auth.py:1` |
| `login(username, pw)` | Validate credentials, return a token or None. | `sample/auth.py:3` |

`USERS` is module-level, so any other code in this file can read or mutate it. The token format
`tok_<user>_<len(password)>` is predictable and reversible — fine for a demo, not for real auth.

### Worked example

Trace `login("alice", "swordfish")`:

1. `username = "alice"`, `password = "swordfish"`.
2. **Line 5:** `"alice" in USERS` → `True` (alice is a key). Continue.
3. **Line 7:** `USERS["alice"]` is `"swordfish"`, equals `password` → match. Continue.
4. **Line 8:** return `f"tok_alice_{len('swordfish')}"` → `"tok_alice_9"`.

Caller receives `"tok_alice_9"`.

Trace `login("alice", "wrong")`:

1. `"alice" in USERS` → `True`. Continue.
2. `USERS["alice"] != "wrong"` → mismatch. Return `None`.
3. Caller receives `None` — indistinguishable from the "no such user" case.

### Edge cases & errors

- **Unknown user** → returns `None`. Caller cannot distinguish from wrong password (intentional:
  avoids leaking which usernames exist).
- **Empty password** → if the stored password were also empty, `"" != ""` is `False`, so it
  would succeed. Currently no user has an empty password, but the check doesn't guard against it.
- **`None` arguments** → `None not in USERS` is `True`, so returns `None` safely. No crash.
- **Concurrency** → `USERS` is a module-level dict; concurrent reads are fine, concurrent writes
  during a login could race. Not relevant for this demo.
- **Security** — this is intentionally insecure: plaintext passwords in source, predictable
  token, no hashing, no rate limiting. Call this out explicitly if the user is reviewing for
  production use.

---

## Notes on adapting this example

- The **Overview → Main flow → Per-symbol → Worked example → Edge cases** order is the Standard
  tier's required structure. Keep that order.
- Every cited line (`sample/auth.py:1`, `:3`, `:5`, `:7`, `:8`) is real and was confirmed by
  reading the file. Do the same — never invent line numbers.
- The worked example traces **two** inputs (a success and a failure), not just the happy path.
  That contrast is what makes the explanation useful.
- The Edge cases section flags the security smell even though the user didn't ask. At Standard
  tier, a one-line callout is right; at Deep tier, expand it; at Beginner, skip it.
