import { format } from 'date-fns';

import type { PreviousArchive, PreviousRejection } from '@/api/join';
import { rejectionReasonText } from '@/api/rejectionEmail';
import { MembershipStatus, type MembershipStatusValue } from '@/models/user';

function formatHistoryDate(iso: string | null): string {
  return iso ? ` on ${format(new Date(iso), 'MMM d, yyyy').toLowerCase()}` : '';
}

const ARCHIVED_WHILE: Partial<Record<MembershipStatusValue, string>> = {
  [MembershipStatus.GuidelinesPaused]: ' while guidelines-paused',
  [MembershipStatus.AttendancePaused]: ' while event rqmt paused',
};

function archiveDetails(archive: PreviousArchive): string {
  const who = archive.archivedByName ? ` by ${archive.archivedByName.toLowerCase()}` : '';
  const pause = archive.pausedStatus ? (ARCHIVED_WHILE[archive.pausedStatus] ?? '') : '';
  return `${formatHistoryDate(archive.archivedAt)}${who}${pause}`;
}

export function PreviousArchiveNote({ archive }: { archive: PreviousArchive | null }) {
  if (!archive) return null;
  return (
    <div className="bg-warning-subtle text-warning mt-2 rounded-md px-3 py-2 text-xs">
      <p>previously archived{archiveDetails(archive)}</p>
      {archive.pausedStatus === MembershipStatus.GuidelinesPaused ? (
        <p className="mt-1 font-medium">
          there&rsquo;s a guidelines pause on their account — they can&rsquo;t be approved or sign
          in until an admin lifts it
        </p>
      ) : null}
    </div>
  );
}

export function EmailArchiveNote({
  archive,
  blocked,
}: {
  archive: PreviousArchive | null;
  blocked: boolean;
}) {
  if (!archive) return null;
  return (
    <div className="bg-warning-subtle text-warning mt-2 rounded-md px-3 py-2 text-xs">
      <p>
        this email belongs to an account with a different phone number, archived
        {archiveDetails(archive)}
      </p>
      {blocked ? (
        <p className="mt-1 font-medium">
          they can&rsquo;t be approved while that account has this email
        </p>
      ) : null}
    </div>
  );
}

export function PreviousRejectionNote({ rejection }: { rejection: PreviousRejection | null }) {
  if (!rejection) return null;
  const who = (rejection.statusChangedByName ?? 'an admin').toLowerCase();
  const when = formatHistoryDate(rejection.statusChangedAt);
  const reason = rejectionReasonText(rejection.rejectionReason, rejection.rejectionNote);
  return (
    <div className="bg-warning-subtle text-warning mt-2 rounded-md px-3 py-2 text-xs">
      <p>
        previously rejected by {who}
        {when}
      </p>
      {reason ? <p className="mt-1 whitespace-pre-wrap">reason: {reason}</p> : null}
    </div>
  );
}
