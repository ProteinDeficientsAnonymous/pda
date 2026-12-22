from community.models import OPEN_JOIN_REQUEST_STATUSES, JoinRequest, JoinRequestStatus
from community.validation import Code, raise_validation

from users.models import MembershipStatus, User

_CONTACT_FIELDS = ("first_name", "last_name", "email", "phone_number")


def sync_tentative_join_request(user: User) -> None:
    """Copy a tentative person's contact details onto their open join request.

    Vetter cards and emails read the request, and phone lookups match on it.
    """
    if user.membership_status != MembershipStatus.TENTATIVE:
        return
    join_request = user.join_requests.filter(status=JoinRequestStatus.TENTATIVE).first()
    if join_request is None:
        return
    others = JoinRequest.objects.exclude(pk=join_request.pk)
    if others.filter(
        phone_number=user.phone_number, status__in=OPEN_JOIN_REQUEST_STATUSES
    ).exists():
        raise_validation(Code.Phone.ALREADY_EXISTS, field="phone_number", status_code=409)
    for field in _CONTACT_FIELDS:
        # The request's email is required, so a cleared account email doesn't blank it.
        if field != "email" or user.email:
            setattr(join_request, field, getattr(user, field))
    join_request.save(update_fields=list(_CONTACT_FIELDS))
