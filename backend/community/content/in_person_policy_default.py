import json

from community.content.prosemirror_html import prosemirror_to_html


def _text(text: str, *, href: str | None = None) -> dict:
    node: dict = {"type": "text", "text": text}
    if href:
        node["marks"] = [{"type": "link", "attrs": {"href": href}}]
    return node


def _heading(text: str) -> dict:
    return {"type": "heading", "attrs": {"level": 2}, "content": [_text(text)]}


def _p(*parts: dict) -> dict:
    return {"type": "paragraph", "content": list(parts)}


def _li(text: str) -> dict:
    return {"type": "listItem", "content": [_p(_text(text))]}


_DOC = {
    "type": "doc",
    "content": [
        _p(
            _text(
                "membership here comes with an expectation of at least 2 official or club "
                "events a year. membership works best when we see each other in person, "
                "and it's what keeps this community connected."
            )
        ),
        _heading("why we ask"),
        _p(
            _text(
                "it keeps us a real community rather than a list of names. there's a safety "
                "side too: members can see each other's phone numbers and emails (unless "
                "someone hides them in their profile settings), so we want everyone in that "
                "network to be someone the community actually knows and who's still active "
                "in it."
            )
        ),
        _heading("what counts"),
        {
            "type": "bulletList",
            "content": [
                _li("official and club events count. an organizer checks you in when you show up."),
                _li("community events are great, but they don't count toward the 2."),
                _li("the count looks at the last 12 months."),
            ],
        },
        _heading("if you're new"),
        _p(
            _text(
                "if you're tentatively approved, coming to an official or club event in person "
                "is what makes you a full member. after that, 2 a year keeps you one."
            )
        ),
        _heading("if you fall behind"),
        _p(
            _text(
                "an admin may pause your membership. while paused you can still sign in, but "
                "members-only pages are locked and you're out of the whatsapp until you're "
                "back. your rsvps to community events are released and any hosting spots are "
                "dropped."
            )
        ),
        _heading("getting back in"),
        _p(
            _text("come to an official or club event on the "),
            _text("calendar", href="/calendar"),
            _text(". once you're at 2 in the last 12 months, full access comes back on its own."),
        ),
        _heading("your contact info"),
        _p(
            _text(
                "you can hide your phone number and email from other members any time in "
                "your profile settings."
            )
        ),
    ],
}

IN_PERSON_POLICY_PM = json.dumps(_DOC)


def in_person_policy_html() -> str:
    return prosemirror_to_html(IN_PERSON_POLICY_PM)
