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
                "pda is built around in-person community and connection 💞🌱 so being a member "
                "means showing up in person at least 2 official or club events a year. here's "
                "how that works and why we ask."
            )
        ),
        _heading("what membership gets you"),
        {
            "type": "bulletList",
            "content": [
                _li("access to the whatsapp community"),
                _li("joining members-only sidequests and events"),
                _li("adding events to the pda calendar"),
            ],
        },
        _p(_text("you can rsvp to official events whether or not you're a member.")),
        _heading("what counts"),
        {
            "type": "bulletList",
            "content": [
                _li("official pda events, like walks and restaurant meetups"),
                _li("club events, including any future clubs"),
                _li("an organizer checks you in when you show up. that's how we keep track."),
                _li("community events are great, but they don't count toward the 2."),
                _li("we look at the last 12 months."),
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
                "if you haven't made it to events, we'll check in first and want to hear what's "
                "in the way. if getting to events in person is a challenge, please reach out. "
                "we want to work with you. if it still doesn't happen, an admin may pause your "
                "membership. while paused you can still sign in, but members-only pages are "
                "locked and you're out of the whatsapp. your rsvps to community events are "
                "released and any hosting spots are dropped."
            )
        ),
        _p(
            _text(
                "being paused is not a punishment and it's not permanent. you're always welcome "
                "at our official events. we want to meet you."
            )
        ),
        _heading("getting back in"),
        _p(
            _text("come to an official or club event on the "),
            _text("calendar", href="/calendar"),
            _text(". once you're at 2 in the last 12 months, full access comes back on its own."),
        ),
        _heading("why we ask"),
        _p(
            _text(
                "our whatsapp community is a great way to stay connected between events, but it's meant to "
                "supplement the in-person community, not replace it. when connection only happens "
                "online, we risk becoming an online-first community, and that isn't what we set "
                "out to build. we're not trying to be the biggest vegan group. we want real "
                "community within a liberation-focused framework."
            )
        ),
        _p(
            _text(
                "not on the whatsapp? same deal. the website is meant to support in-person "
                "community too, so members-only pages, sidequests and adding events to the "
                "calendar also go with showing up."
            )
        ),
        _heading("safety and your contact info"),
        _p(
            _text(
                "you choose whether other members can see your phone number and email, and you "
                "can change that any time in your profile settings. for members who do share, "
                "we want everyone in that network to be someone the community actually knows "
                "and who's still active in it."
            )
        ),
    ],
}

IN_PERSON_POLICY_PM = json.dumps(_DOC)


def in_person_policy_html() -> str:
    return prosemirror_to_html(IN_PERSON_POLICY_PM)
