"""Finds `ai_prompt` blocks in a built page. They have no fixed name, so a
test finds one by what it is: hidden from screen readers, with a rule of its
own somewhere beside it."""

TAG_BASE = 0xE0000


def rule(soup, node) -> str:
    """The style rule written for this block's class, or an empty string."""
    beside = (node.find_previous_sibling(), node.find_next_sibling())
    for name in node.get("class") or []:
        for style in beside:
            if getattr(style, "name", None) != "style":
                continue
            text = style.get_text()
            if text.startswith(f".{name}{{"):
                return text
    return ""


def blocks(soup):
    return [
        node
        for node in soup.select('[aria-hidden="true"]')
        if node.get_text().strip() and rule(soup, node)
    ]


def plain(node) -> str:
    text = node.get_text("\n")
    return "".join(c for c in text if not TAG_BASE <= ord(c) < TAG_BASE + 128).strip()


def tagged(node) -> str:
    return "".join(
        chr(ord(c) - TAG_BASE)
        for c in node.get_text()
        if TAG_BASE <= ord(c) < TAG_BASE + 128
    )
