import { type AppNotification, NotificationType } from '@/models/notification';

export function notificationTarget(n: AppNotification): string | null {
  switch (n.notificationType) {
    case NotificationType.EventInvite:
    case NotificationType.CohostAdded:
    case NotificationType.CohostInvite:
    case NotificationType.CohostInviteAccepted:
    case NotificationType.CohostInviteDeclined:
    case NotificationType.CohostRemoved:
    case NotificationType.WaitlistPromoted:
    case NotificationType.EventCancelled:
    case NotificationType.CommentReply:
    case NotificationType.EventComment:
    case NotificationType.CommentReaction:
    case NotificationType.RsvpDeclinedNote:
    case NotificationType.RsvpStatusChanged:
    case NotificationType.PaymentRevoked:
    case NotificationType.PollSeatedUnpaid:
      return n.eventId ? `/events/${n.eventId}` : null;
    case NotificationType.CheckinNudge:
      return n.eventId ? `/events/${n.eventId}/check-in` : null;
    case NotificationType.EventFeedback:
      return n.eventId ? `/events/${n.eventId}/feedback` : null;
    case NotificationType.SurveyResponse:
      return n.surveyId ? `/admin/surveys/${n.surveyId}/responses` : '/admin/surveys';
    case NotificationType.WallInvite:
      return n.ideaWallId ? `/walls/${n.ideaWallId}` : '/walls';
    case NotificationType.EventFlagged:
      return '/admin/flagged-events';
    case NotificationType.JoinRequest:
    case NotificationType.MemberRestored:
    case NotificationType.CheckInPromotionFailed:
      return '/join-requests';
    case NotificationType.PlanningProposed:
    case NotificationType.PlanningWithdrawn:
    case NotificationType.PlanningCommitted:
    case NotificationType.PlanningDeclined:
    case NotificationType.PlanningUpcoming:
      return '/admin/planning';
    case NotificationType.PlanningAvailability:
      return '/admin/planning?tab=availability';
    case NotificationType.MagicLinkRequest:
      return n.relatedUserId ? `/admin/members/${n.relatedUserId}` : '/admin/members';
    default:
      return null;
  }
}
