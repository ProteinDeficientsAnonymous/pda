export const NotificationType = {
  EventInvite: 'event_invite',
  EventFlagged: 'event_flagged',
  JoinRequest: 'join_request',
  CohostAdded: 'cohost_added', // legacy; pre-#363 invite-approval flow
  CohostInvite: 'cohost_invite',
  CohostInviteAccepted: 'cohost_invite_accepted',
  CohostInviteDeclined: 'cohost_invite_declined',
  CohostRemoved: 'cohost_removed',
  MagicLinkRequest: 'magic_link_request',
  WaitlistPromoted: 'waitlist_promoted',
  EventCancelled: 'event_cancelled',
  CommentReply: 'comment_reply',
  EventComment: 'event_comment',
  CommentReaction: 'comment_reaction',
  RsvpDeclinedNote: 'rsvp_declined_note',
  RsvpStatusChanged: 'rsvp_status_changed',
  CheckinNudge: 'checkin_nudge',
  PaymentRevoked: 'payment_revoked',
  EventFeedback: 'event_feedback',
  SurveyResponse: 'survey_response',
  PollSeatedUnpaid: 'poll_seated_unpaid',
  EventUnpublished: 'event_unpublished',
  MemberRestored: 'member_restored',
  CheckInPromotionFailed: 'check_in_promotion_failed',
  PlanningProposed: 'planning_proposed',
  PlanningWithdrawn: 'planning_withdrawn',
  PlanningCommitted: 'planning_committed',
  PlanningDeclined: 'planning_declined',
  PlanningUpcoming: 'planning_upcoming',
  PlanningAvailability: 'planning_availability',
  AccountDeleted: 'account_deleted',
  WallInvite: 'wall_invite',
} as const;

export interface AppNotification {
  id: string;
  notificationType: string;
  eventId: string | null;
  surveyId: string | null;
  ideaWallId: string | null;
  relatedUserId: string | null;
  message: string;
  isRead: boolean;
  createdAt: string;
}
