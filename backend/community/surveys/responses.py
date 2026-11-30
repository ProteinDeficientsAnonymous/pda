"""Admin survey response listing and deletion endpoints."""

import logging
from uuid import UUID

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from ninja import Router
from ninja.responses import Status
from users.helpers import visible_display_name
from users.permissions import PermissionKey

from community.models import Survey, SurveyResponse
from community.shared import ErrorOut, day_only, sort_by_day_then_id
from community.surveys.schemas import SurveyResponseOut
from community.validation import Code, raise_validation

router = Router()


def ordered_responses(survey: Survey, event_id: UUID | None = None) -> list[SurveyResponse]:
    qs = survey.responses.select_related("user", "event")
    if event_id is not None:
        qs = qs.filter(event_id=event_id)
    responses = list(qs)
    if survey.anonymous:
        sort_by_day_then_id(responses, lambda r: r.submitted_at)
    return responses


def load_survey_for_responses(request, survey_id: UUID, endpoint: str) -> Survey:
    """Load a survey for an endpoint that exposes response data, gated on MANAGE_SURVEYS.

    request(HttpRequest): the authenticated request.
    survey_id(UUID): survey to load.
    endpoint(str): operation name recorded in the permission-denied audit entry.
    return(Survey): the survey, with questions prefetched.
    """
    if not request.auth.has_permission(PermissionKey.MANAGE_SURVEYS):
        audit_log(
            logging.WARNING,
            "permission_denied",
            request,
            persist=False,
            target=AuditTarget(
                type=AuditTargetType.SURVEY,
                id=str(survey_id),
                details={
                    "endpoint": endpoint,
                    "required_permission": PermissionKey.MANAGE_SURVEYS,
                },
            ),
        )
        raise_validation(Code.Perm.DENIED, status_code=403, action="manage_surveys")
    try:
        return Survey.objects.prefetch_related("questions").get(id=survey_id)
    except Survey.DoesNotExist:
        raise_validation(Code.Survey.NOT_FOUND, status_code=404)


def _admin_response_out(r: SurveyResponse, viewer, attribute: bool) -> SurveyResponseOut:
    """attribute=False masks the responder and exact submit time, for anonymous surveys."""
    show = attribute and r.user is not None
    return SurveyResponseOut(
        id=str(r.id),
        user_id=str(r.user_id) if show else None,
        user_name=visible_display_name(r.user, viewer) if show else None,
        answers=r.answers,
        submitted_at=r.submitted_at if attribute else day_only(r.submitted_at),
        event_id=str(r.event_id) if r.event_id else None,
        event_title=r.event.title if r.event else None,
        event_start=r.event.start_datetime if r.event else None,
    )


@router.get(
    "/surveys/{survey_id}/responses/",
    response={200: list[SurveyResponseOut], 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def list_survey_responses(request, survey_id: UUID, event_id: UUID | None = None):
    survey = load_survey_for_responses(request, survey_id, "list_survey_responses")
    attribute = not survey.anonymous
    responses = ordered_responses(survey, event_id)
    return Status(200, [_admin_response_out(r, request.auth, attribute) for r in responses])


@router.delete(
    "/surveys/{survey_id}/responses/{response_id}/",
    response={204: None, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def delete_survey_response(request, survey_id: UUID, response_id: UUID):
    if not request.auth.has_permission(PermissionKey.MANAGE_SURVEYS):
        audit_log(
            logging.WARNING,
            "permission_denied",
            request,
            persist=False,
            target=AuditTarget(
                type=AuditTargetType.SURVEY,
                id=str(survey_id),
                details={
                    "endpoint": "delete_survey_response",
                    "response_id": str(response_id),
                    "required_permission": PermissionKey.MANAGE_SURVEYS,
                },
            ),
        )
        raise_validation(Code.Perm.DENIED, status_code=403, action="manage_surveys")
    try:
        response = SurveyResponse.objects.get(id=response_id, survey_id=survey_id)
    except SurveyResponse.DoesNotExist:
        raise_validation(Code.Survey.RESPONSE_NOT_FOUND, status_code=404)
    response.delete()
    audit_log(
        logging.INFO,
        "survey_response_deleted",
        request,
        target=AuditTarget(
            type=AuditTargetType.SURVEY,
            id=str(survey_id),
            details={"response_id": str(response_id)},
        ),
    )
    return Status(204, None)
