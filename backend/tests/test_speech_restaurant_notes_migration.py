import importlib
import json

import pytest
from community.models import SpeechTemplate
from community.speech.seed import blank, default_template_docs, p, ul
from django.apps import apps

migration = importlib.import_module("community.migrations.0173_speech_restaurant_notes_blank")


def _doc(*blocks):
    return json.dumps({"type": "doc", "content": list(blocks)})


def _run(walk_pm="", restaurant_pm=""):
    SpeechTemplate.objects.update_or_create(
        pk=1, defaults={"walk_pm": walk_pm, "restaurant_pm": restaurant_pm}
    )
    migration._add_notes_blank(apps, None)
    return SpeechTemplate.get()


@pytest.mark.django_db
def test_walk_notes_follow_walk_details_in_list():
    details, notes = (blank("walk_details"),), (blank("restaurant_notes"),)
    template = _run(walk_pm=_doc(ul(("slow",), details), p("intros")))
    assert template.walk_pm == _doc(ul(("slow",), details, notes), p("intros"))


@pytest.mark.django_db
def test_walk_notes_follow_walk_details_paragraph():
    template = _run(walk_pm=_doc(p(blank("walk_details")), p("intros")))
    assert template.walk_pm == _doc(
        p(blank("walk_details")), p(blank("restaurant_notes")), p("intros")
    )


@pytest.mark.django_db
def test_restaurant_notes_replace_the_buffet_line():
    shuffle = p("About halfway through we'll prompt you to shuffle")
    template = _run(restaurant_pm=_doc(p("hi"), p(migration._BUFFET_LINE), shuffle))
    assert template.restaurant_pm == _doc(p("hi"), p(blank("restaurant_notes")), shuffle)


@pytest.mark.django_db
def test_an_edited_buffet_line_is_kept_with_notes_before_the_shuffle():
    shuffle = p("About halfway through we'll prompt you to shuffle")
    template = _run(restaurant_pm=_doc(p("the buffet is $20"), shuffle))
    assert template.restaurant_pm == _doc(
        p("the buffet is $20"), p(blank("restaurant_notes")), shuffle
    )


@pytest.mark.django_db
def test_notes_go_last_without_an_anchor():
    template = _run(walk_pm=_doc(p("hi")), restaurant_pm=_doc(p("hi")))
    expected = _doc(p("hi"), p(blank("restaurant_notes")))
    assert (template.walk_pm, template.restaurant_pm) == (expected, expected)


@pytest.mark.django_db
def test_docs_that_already_have_notes_are_unchanged():
    _, walk, restaurant = (json.dumps(doc) for doc in default_template_docs())
    template = _run(walk, restaurant)
    assert (template.walk_pm, template.restaurant_pm) == (walk, restaurant)


@pytest.mark.django_db
def test_empty_docs_stay_empty():
    template = _run()
    assert (template.walk_pm, template.restaurant_pm) == ("", "")
