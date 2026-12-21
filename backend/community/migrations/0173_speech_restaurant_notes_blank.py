import json

from django.db import migrations

_NOTES_KEY = "restaurant_notes"
_BUFFET_LINE = (
    "A reminder that the buffet is included but any drinks you order will be extra and "
    "you'll order and pay for those separately!"
)
_SHUFFLE_START = "About halfway through"


def _has_blank(node, key):
    if not isinstance(node, dict):
        return False
    if node.get("type") == "speechBlank" and (node.get("attrs") or {}).get("key") == key:
        return True
    return any(_has_blank(child, key) for child in node.get("content") or [])


def _notes_paragraph():
    return {
        "type": "paragraph",
        "content": [{"type": "speechBlank", "attrs": {"key": _NOTES_KEY}}],
    }


def _insert_after_walk_details(nodes):
    for index, node in enumerate(nodes):
        if not _has_blank(node, "walk_details"):
            continue
        if node["type"] == "listItem":
            nodes.insert(index + 1, {"type": "listItem", "content": [_notes_paragraph()]})
        elif node["type"] in ("bulletList", "orderedList"):
            _insert_after_walk_details(node["content"])
        else:
            nodes.insert(index + 1, _notes_paragraph())
        return
    nodes.append(_notes_paragraph())


def _text(node):
    if not isinstance(node, dict):
        return ""
    return node.get("text", "") + "".join(_text(child) for child in node.get("content") or [])


def _replace_buffet_line(nodes):
    texts = [_text(node).strip() for node in nodes]
    if _BUFFET_LINE in texts:
        nodes[texts.index(_BUFFET_LINE)] = _notes_paragraph()
        return
    shuffle = [i for i, text in enumerate(texts) if text.startswith(_SHUFFLE_START)]
    nodes.insert(shuffle[0] if shuffle else len(nodes), _notes_paragraph())


def _with_notes(raw, insert):
    """Return the doc with the notes blank added, or unchanged if empty, unreadable or done."""
    try:
        doc = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(doc, dict) or not doc.get("content") or _has_blank(doc, _NOTES_KEY):
        return raw
    insert(doc["content"])
    return json.dumps(doc)


def _add_notes_blank(apps, _schema_editor):
    templates = apps.get_model("community", "SpeechTemplate").objects
    for template in templates.all():
        templates.filter(pk=template.pk).update(
            walk_pm=_with_notes(template.walk_pm, _insert_after_walk_details),
            restaurant_pm=_with_notes(template.restaurant_pm, _replace_buffet_line),
        )


class Migration(migrations.Migration):
    dependencies = [
        ("community", "0172_event_type_side_quest_label"),
    ]

    operations = [
        migrations.RunPython(_add_notes_blank, migrations.RunPython.noop),
    ]
