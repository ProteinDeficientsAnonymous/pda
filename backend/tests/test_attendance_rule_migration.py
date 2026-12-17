import importlib
import json

import pytest
from community.models import FAQ, CommunityGuidelines
from django.apps import apps

migration = importlib.import_module(
    "community.migrations.0167_append_attendance_rule_to_faq_and_guidelines"
)

EXISTING_PM = json.dumps(
    {
        "type": "doc",
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": "admin text"}]}],
    }
)


def _seed(model, html="<p>admin text</p>", pm=EXISTING_PM):
    model.objects.update_or_create(pk=1, defaults={"content_html": html, "content_pm": pm})


@pytest.mark.django_db
def test_appends_to_both_pages_without_touching_existing_content():
    _seed(FAQ)
    _seed(CommunityGuidelines)

    migration.append_attendance_rule(apps, None)

    for model in (FAQ, CommunityGuidelines):
        page = model.objects.get(pk=1)
        assert page.content_html.startswith("<p>admin text</p>")
        assert 'href="/in-person-policy"' in page.content_html
        nodes = json.loads(page.content_pm)["content"]
        assert nodes[0]["content"][0]["text"] == "admin text"
        assert nodes[-1]["content"][1]["marks"][0]["attrs"]["href"] == "/in-person-policy"


@pytest.mark.django_db
def test_is_idempotent():
    _seed(FAQ)
    _seed(CommunityGuidelines)

    migration.append_attendance_rule(apps, None)
    first = (FAQ.objects.get(pk=1).content_html, CommunityGuidelines.objects.get(pk=1).content_pm)
    migration.append_attendance_rule(apps, None)

    assert (
        FAQ.objects.get(pk=1).content_html,
        CommunityGuidelines.objects.get(pk=1).content_pm,
    ) == first


@pytest.mark.django_db
def test_skips_page_that_already_links_policy():
    html = '<p>see <a href="/in-person-policy">policy</a></p>'
    _seed(FAQ, html=html)

    migration.append_attendance_rule(apps, None)

    assert FAQ.objects.get(pk=1).content_html == html


@pytest.mark.django_db
def test_html_only_page_keeps_pm_untouched():
    _seed(FAQ, pm="")

    migration.append_attendance_rule(apps, None)

    page = FAQ.objects.get(pk=1)
    assert page.content_pm == ""
    assert "/in-person-policy" in page.content_html


@pytest.mark.django_db
def test_no_rows_is_a_noop():
    FAQ.objects.all().delete()
    CommunityGuidelines.objects.all().delete()

    migration.append_attendance_rule(apps, None)

    assert not FAQ.objects.exists()
