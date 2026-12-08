from __future__ import annotations

import re


def _extract_braced(source: str, pattern: str, label: str) -> tuple[str, int]:
    match = re.search(pattern, source)
    if match is None:
        raise ValueError(f"pinned source declaration not found: {label}")
    opening = source.find("{", match.end())
    if opening < 0:
        raise ValueError(f"pinned source declaration has no body: {label}")

    depth = 0
    state = "code"
    escaped = False
    index = opening
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if state == "line_comment":
            if char == "\n":
                state = "code"
        elif state == "block_comment":
            if char == "*" and following == "/":
                state = "code"
                index += 1
        elif state in {"string", "character"}:
            quote = '"' if state == "string" else "'"
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                state = "code"
        else:
            if char == "/" and following == "/":
                state = "line_comment"
                index += 1
            elif char == "/" and following == "*":
                state = "block_comment"
                index += 1
            elif char == '"':
                state = "string"
            elif char == "'":
                state = "character"
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return source[match.start():index + 1], source.count("\n", 0, match.start()) + 1
        index += 1
    raise ValueError(f"pinned source declaration braces did not balance: {label}")


def extract_method(source: str, method_name: str) -> tuple[str, int]:
    """Extract a private static void method, including braces and line number."""
    pattern = r"\bprivate\s+static\s+void\s+" + re.escape(method_name) + r"\s*\("
    return _extract_braced(source, pattern, f"method {method_name}")


def extract_declaration(source: str, pattern: str, label: str) -> tuple[str, int]:
    """Extract a class or block declaration matched by a caller-supplied regex."""
    return _extract_braced(source, pattern, label)
