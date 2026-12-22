import type { Member } from '@/api/users';
import { MEMBER_STATUSES, MembershipStatus, type MembershipStatusValue } from '@/models/user';

export { isAttendancePaused } from '@/models/user';

const MANAGED_STATUSES: readonly MembershipStatusValue[] = [
  ...MEMBER_STATUSES,
  MembershipStatus.Tentative,
];

export function isArchived(member: Pick<Member, 'membershipStatus'>): boolean {
  return member.membershipStatus === MembershipStatus.Archived;
}

export function isGuidelinesPaused(
  member: Pick<Member, 'membershipStatus' | 'statusBeforeArchive'>,
): boolean {
  const status = isArchived(member) ? member.statusBeforeArchive : member.membershipStatus;
  return status === MembershipStatus.GuidelinesPaused;
}

/** return(boolean): false for someone archived before they were a member, whom the api refuses to pause */
export function canPauseArchived(member: Pick<Member, 'statusBeforeArchive'>): boolean {
  return (
    member.statusBeforeArchive !== MembershipStatus.Tentative &&
    member.statusBeforeArchive !== MembershipStatus.None
  );
}

export function isTentative(member: Pick<Member, 'membershipStatus'>): boolean {
  return member.membershipStatus === MembershipStatus.Tentative;
}

export function isManagedMember(member: Pick<Member, 'membershipStatus'>): boolean {
  return MANAGED_STATUSES.includes(member.membershipStatus);
}
