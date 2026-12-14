from __future__ import annotations

import html
import re

import nh3

_ALLOWED_TAGS = {
    "a",
    "b",
    "blockquote",
    "br",
    "code",
    "div",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "li",
    "ol",
    "p",
    "pre",
    "s",
    "span",
    "strong",
    "table",
    "tbody",
    "td",
    "th",
    "thead",
    "tr",
    "u",
    "ul",
}

_ALLOWED_ATTRIBUTES = {
    "a": {"href", "title"},
}

_BLANK_LINES = re.compile(r"\n{3,}")
_LINE_SPLIT = re.compile(r"\n")


def sanitize_html(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = nh3.clean(
        value,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
        strip_comments=True,
    ).strip()
    return cleaned or None


def plain_text(value: str | None) -> str | None:
    if not value:
        return None
    text = html.unescape(value)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</(p|div|li|h[1-6])>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = _BLANK_LINES.sub("\n\n", text)
    text = "\n".join(line.strip() for line in _LINE_SPLIT.split(text))
    return text.strip() or None


def text_to_html(value: str | None) -> str | None:
    text = plain_text(value)
    if not text:
        return None
    blocks = [block.strip() for block in re.split(r"\n{2,}", text) if block.strip()]
    if len(blocks) <= 1 and "\n" not in text:
        return f"<p>{html.escape(text)}</p>"
    rendered: list[str] = []
    for block in blocks:
        lines = [html.escape(line) for line in block.split("\n") if line.strip()]
        rendered.append("<p>" + "<br>".join(lines) + "</p>")
    return "".join(rendered)


def ensure_html(description: str | None, description_html: str | None) -> str | None:
    if description_html:
        return sanitize_html(description_html)
    return sanitize_html(text_to_html(description))
