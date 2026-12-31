"""Finds `ai_prompt` blocks in a built page. They have no fixed name, so a
test finds one the way html-to-pdf.js does: hidden from screen readers and
styled by the rule just before it."""

TAG_BASE = 0xE0000


def blocks(soup):
    return [
        node
        for node in soup.select('[aria-hidden="true"]')
        if getattr(node.find_previous_sibling(), "name", None) == "style"
        and node.get_text().strip()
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
