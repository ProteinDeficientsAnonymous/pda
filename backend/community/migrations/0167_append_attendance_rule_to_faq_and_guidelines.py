import json

from django.db import migrations

POLICY_PATH = "/in-person-policy"
LINK_TEXT = "in-person policy"

FAQ_QUESTION = "do i have to come to events?"
FAQ_ANSWER = (
    "yes — we ask every member to come to at least 2 official or club events a year. it keeps the "
    "community connected, and it keeps our member network (members can see each other's phone "
    "numbers and emails unless they hide them) made up of people who are still active. details are "
    "in the "
)
GUIDELINES_HEADING = "attending events"
GUIDELINES_TEXT = (
    "i agree to come to at least 2 official or club events a year. this keeps our community "
    "connected and our member network made up of people who are still active. see the "
)


def _link_mark():
    return {
        "type": "link",
        "attrs": {
            "href": POLICY_PATH,
            "target": "_blank",
            "rel": "noopener noreferrer",
            "class": None,
            "title": None,
        },
    }


def _paragraph(text):
    return {
        "type": "paragraph",
        "attrs": {"textAlign": None},
        "content": [
            {"type": "text", "text": text},
            {"type": "text", "text": LINK_TEXT, "marks": [_link_mark()]},
            {"type": "text", "text": "."},
        ],
    }


def _heading(text, level, bold):
    node = {"type": "text", "text": text}
    if bold:
        node["marks"] = [{"type": "bold"}]
    return {"type": "heading", "attrs": {"textAlign": None, "level": level}, "content": [node]}


def _html(heading_tag, heading, text):
    return f'<{heading_tag}>{heading}</{heading_tag}><p>{text}<a href="{POLICY_PATH}">{LINK_TEXT}</a>.</p>'


def append_section(page, heading, text, level, bold):
    """Append a heading + paragraph to a page's pm and html content.

    param(page): FAQ or CommunityGuidelines row
    return(bool): False when the page already links the policy page (no change made)
    """
    if POLICY_PATH in page.content_html or POLICY_PATH in page.content_pm:
        return False
    nodes = [_heading(heading, level, bold), _paragraph(text)]
    try:
        doc = json.loads(page.content_pm) if page.content_pm else None
    except ValueError:
        doc = None
    if isinstance(doc, dict) and isinstance(doc.get("content"), list):
        doc["content"].extend(nodes)
    elif not page.content_pm and not page.content_html:
        doc = {"type": "doc", "content": nodes}
    else:
        # existing html without usable pm: leave pm alone rather than replace admin content
        doc = None
    if doc is not None:
        page.content_pm = json.dumps(doc)
    page.content_html = page.content_html + _html(f"h{level}", heading, text)
    return True


def append_attendance_rule(apps, schema_editor):
    FAQ = apps.get_model("community", "FAQ")
    CommunityGuidelines = apps.get_model("community", "CommunityGuidelines")
    faq = FAQ.objects.filter(pk=1).first()
    if faq and append_section(faq, FAQ_QUESTION, FAQ_ANSWER, level=2, bold=True):
        faq.save(update_fields=["content_pm", "content_html"])
    guidelines = CommunityGuidelines.objects.filter(pk=1).first()
    if guidelines and append_section(
        guidelines, GUIDELINES_HEADING, GUIDELINES_TEXT, level=2, bold=False
    ):
        guidelines.save(update_fields=["content_pm", "content_html"])


class Migration(migrations.Migration):
    dependencies = [("community", "0166_eventrsvp_fund_covered")]

    operations = [migrations.RunPython(append_attendance_rule, migrations.RunPython.noop)]
