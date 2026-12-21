from users.permissions import PermissionKey

from community.cohosts.invite_helpers import has_pending_cohost_invite
from community.events._hosts import is_draft_host
from community.events.helpers import can_see_invite_only, event_co_host_ids
from community.models import Event, PageVisibility, RSVPStatus
from community.validation import Code, raise_validation


def _can_see_draft(event: Event, auth_user) -> bool:
    """Draft hosts (as the drafts list shows them), managers, and pending cohost invitees."""
    if not auth_user:
        return False
    return (
        is_draft_host(event, auth_user)
        or auth_user.has_permission(PermissionKey.MANAGE_EVENTS)
        or has_pending_cohost_invite(event, auth_user)
    )


def enforce_event_read_visibility(event: Event, auth_user) -> None:
    """Raise the right ValidationException if `auth_user` shouldn't see this event."""
    if event.is_deleted:
        raise_validation(Code.Event.NOT_FOUND, status_code=404)
    if event.is_draft and not _can_see_draft(event, auth_user):
        raise_validation(Code.Event.PERM_DENIED, status_code=403, action="view_draft_event")
    if event.visibility != PageVisibility.PUBLIC and auth_user is None:
        raise_validation(Code.Event.NOT_FOUND, status_code=404)
    if event.visibility == PageVisibility.INVITE_ONLY:
        if not _can_see_invite_only_event(auth_user, event):
            raise_validation(
                Code.Event.PERM_DENIED, status_code=403, action="view_invite_only_event"
            )


def _can_see_invite_only_event(user, event: Event) -> bool:
    """Invite-only visibility without hydrating invitees; guests with an rsvp and pending cohosts count."""
    if user is None:
        return False
    if can_see_invite_only(user, event_co_host_ids(event), set(), event.created_by_id):
        return True
    return (
        event.invited_users.filter(pk=user.pk).exists()
        or event.rsvps.filter(user=user).exclude(status=RSVPStatus.REMOVED).exists()
        or has_pending_cohost_invite(event, user)
    )
