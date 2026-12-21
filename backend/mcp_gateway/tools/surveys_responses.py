from typing import Any
from uuid import UUID

from community.models import SurveyQuestionType
from community.surveys.responses import list_survey_responses
from users.models import User

from mcp_gateway.fields import local_time
from mcp_gateway.view_calls import call_view

_EMPTY = (None, "", [], {})


def _answer(response: dict[str, Any], qid: str, anonymous: bool) -> dict[str, Any] | None:
    answer = (response["answers"].get(qid) or {}).get("answer")
    if answer in _EMPTY:
        return None
    submitted = local_time(response["submitted_at"]) or ""
    row: dict[str, Any] = {
        "answer": answer,
        "submitted_at": submitted[:10] if anonymous else submitted,
    }
    if not anonymous:
        row["respondent"] = response["user_name"]
    if response["event_title"]:
        row["event"] = response["event_title"]
    return row


async def responses_page(
    user: User, survey: dict[str, Any], limit: int, offset: int
) -> dict[str, Any]:
    """return(dict): one page of a get_survey_admin body's responses, grouped per question."""
    responses = await call_view(list_survey_responses, user, survey_id=UUID(survey["id"]))
    page = responses[offset : offset + limit]
    questions = []
    for q in survey["questions"]:
        if q["field_type"] == SurveyQuestionType.SECTION:
            continue
        rows = (_answer(r, q["id"], survey["anonymous"]) for r in page)
        questions.append(
            {
                **{key: q[key] for key in ("id", "label", "field_type")},
                "answers": [row for row in rows if row],
            }
        )
    more = offset + limit < len(responses)
    return {"next_offset": offset + limit if more else None, "questions": questions}
