from typing import Any

from community.content.html_sanitize import sanitize_content_html
from community.content.prosemirror_html import parse_prosemirror_doc, render_nodes
from community.models import EventFormat, SpeechTemplate
from community.speech.blanks import BLANKS, CLUB_NAME, SpeechValues

_PLACEHOLDER = "____"


def _doc_content(pm_json: str) -> list[dict]:
    doc = parse_prosemirror_doc(pm_json)
    if doc is None:
        return []
    return [n for n in (doc.get("content") or []) if isinstance(n, dict)]


def _is_blank(node: Any) -> bool:
    return isinstance(node, dict) and node.get("type") == "speechBlank"


def _blank_key(node: dict) -> str:
    return (node.get("attrs") or {}).get("key", "")


def _text_node(text: str) -> dict:
    return {"type": "text", "text": text}


def _list_items(values: SpeechValues, key: str) -> list[str]:
    value = values.get(key)
    return [v for v in value if v] if isinstance(value, list) else []


def _inline_text(node: dict, values: SpeechValues) -> str:
    key = _blank_key(node)
    blank = BLANKS.get(key)
    if blank is None:
        return _PLACEHOLDER
    if blank.is_list:
        return ", ".join(_list_items(values, key)) or _PLACEHOLDER
    value = values.get(key)
    return value if isinstance(value, str) and value else _PLACEHOLDER


def _list_blank_paragraph(node: dict, values: SpeechValues) -> dict | None:
    """A paragraph holding only a list blank becomes a bullet list (or a placeholder paragraph)."""
    content = node.get("content") or []
    if len(content) != 1 or not _is_blank(content[0]):
        return None
    key = _blank_key(content[0])
    blank = BLANKS.get(key)
    if blank is None or not blank.is_list:
        return None
    items = _list_items(values, key)
    if not items:
        return {"type": "paragraph", "content": [_text_node(_PLACEHOLDER)]}
    return {
        "type": "bulletList",
        "content": [
            {
                "type": "listItem",
                "content": [{"type": "paragraph", "content": [_text_node(item)]}],
            }
            for item in items
        ],
    }


def _fill_node(node: dict, values: SpeechValues) -> dict:
    if node.get("type") == "paragraph":
        replaced = _list_blank_paragraph(node, values)
        if replaced is not None:
            return replaced
    children = node.get("content")
    if not isinstance(children, list):
        return node
    node["content"] = [
        _text_node(_inline_text(c, values)) if _is_blank(c) else _fill_node(c, values)
        for c in children
        if isinstance(c, dict)
    ]
    return node


def render_speech_html(template: SpeechTemplate, event_format: str, values: SpeechValues) -> str:
    format_pm = (
        template.restaurant_pm if event_format == EventFormat.RESTAURANT else template.walk_pm
    )
    content = _doc_content(template.shared_pm) + _doc_content(format_pm)
    filled = [_fill_node(node, values) for node in content]
    return sanitize_content_html(render_nodes(filled))


def _club_chip_text(node: dict, club_name: str) -> dict:
    text = _text_node(club_name if _blank_key(node) == CLUB_NAME else _PLACEHOLDER)
    if node.get("marks"):
        text["marks"] = node["marks"]
    return text


def _fill_club_node(node: dict, club_name: str) -> dict:
    children = node.get("content")
    if not isinstance(children, list):
        return node
    node["content"] = [
        _club_chip_text(c, club_name) if _is_blank(c) else _fill_club_node(c, club_name)
        for c in children
        if isinstance(c, dict)
    ]
    return node


def render_club_speech_html(template: SpeechTemplate, club_name: str) -> str:
    content = _doc_content(template.club_pm)
    filled = [_fill_club_node(node, club_name or _PLACEHOLDER) for node in content]
    return sanitize_content_html(render_nodes(filled))
