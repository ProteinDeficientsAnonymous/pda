"""In-person policy endpoints."""

import logging

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from ninja import Router
from ninja.responses import Status
from users.permissions import PermissionKey

from community.content._render import render_content_payload
from community.content.guidelines import GuidelinesOut, GuidelinesPatchIn
from community.models import InPersonPolicy
from community.shared import ErrorOut
from community.validation import Code, raise_validation

router = Router()


def _out(obj: InPersonPolicy) -> GuidelinesOut:
    return GuidelinesOut(
        content=obj.content,
        content_pm=obj.content_pm,
        content_html=obj.content_html,
        updated_at=obj.updated_at,
    )


@router.get("/in-person-policy/", response={200: GuidelinesOut}, auth=None)
def get_in_person_policy(request):
    return Status(200, _out(InPersonPolicy.get()))


@router.patch("/in-person-policy/", response={200: GuidelinesOut, 403: ErrorOut}, auth=gated_jwt)
def update_in_person_policy(request, payload: GuidelinesPatchIn):
    if not request.auth.has_permission(PermissionKey.EDIT_IN_PERSON_POLICY):
        audit_log(
            logging.WARNING,
            "permission_denied",
            request,
            persist=False,
            target=AuditTarget(
                details={
                    "endpoint": "update_in_person_policy",
                    "required_permission": PermissionKey.EDIT_IN_PERSON_POLICY,
                }
            ),
        )
        raise_validation(Code.Perm.DENIED, status_code=403, action="manage_in_person_policy")
    policy = InPersonPolicy.get()
    rendered = render_content_payload(prosemirror=payload.content_pm)
    policy.content = rendered.content
    policy.content_pm = rendered.content_pm
    policy.content_html = rendered.content_html
    policy.save()
    audit_log(
        logging.INFO,
        "in_person_policy_updated",
        request,
        target=AuditTarget(
            type=AuditTargetType.IN_PERSON_POLICY, details={"format": "prosemirror"}
        ),
    )
    return Status(200, _out(policy))
