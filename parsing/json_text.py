from __future__ import annotations


def extract_json_object(
    raw: str,
) -> str:
    """
    Recover a JSON object from surrounding text.

    Ollama honours format="json", but reasoning models and other
    providers routinely wrap output in fences or commentary.
    Scanning for the first balanced object keeps every parser
    provider-independent.

    String literals are tracked so that braces inside a
    description or a patch body never terminate the scan early.

    Shared by the planner and the executor: both turn untrusted
    model text into typed data and must agree on where the JSON
    begins and ends.
    """

    start = raw.find("{")

    if start == -1:
        return raw

    depth = 0
    in_string = False
    escaped = False

    for position in range(
        start,
        len(raw),
    ):
        character = raw[position]

        if in_string:

            if escaped:
                escaped = False

            elif character == "\\":
                escaped = True

            elif character == '"':
                in_string = False

            continue

        if character == '"':
            in_string = True

        elif character == "{":
            depth += 1

        elif character == "}":
            depth -= 1

            if depth == 0:
                return raw[
                    start:position + 1
                ]

    return raw[start:]
