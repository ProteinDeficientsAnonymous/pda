import { Link } from 'react-router-dom';

import type { Member } from '@/api/users';
import { formatPhone } from '@/utils/formatPhone';

import { PauseBadges } from './PauseBadges';

export function MemberDetailHeader({ member }: { member: Member }) {
  return (
    <>
      <Link to="/admin/members" className="text-muted mb-4 inline-block text-sm hover:underline">
        ← back to members
      </Link>

      <header className="mb-6 flex flex-col items-center gap-3 text-center">
        <MemberAvatar member={member} />
        <div className="flex flex-col items-center gap-1">
          <h1 className="text-2xl font-medium tracking-tight">
            {member.fullName || formatPhone(member.phoneNumber)}
          </h1>
          <p className="text-foreground-secondary text-sm">{formatPhone(member.phoneNumber)}</p>
          {member.email ? (
            <p className="text-foreground-secondary text-sm">{member.email}</p>
          ) : null}
          <div className="mt-1 flex flex-wrap justify-center gap-1">
            <PauseBadges member={member} />
          </div>
        </div>
      </header>
    </>
  );
}

function MemberAvatar({ member }: { member: Member }) {
  const initials = (member.fullName || member.phoneNumber).slice(0, 2).toLowerCase() || '?';
  if (member.profilePhotoUrl) {
    return (
      <img src={member.profilePhotoUrl} alt="" className="h-28 w-28 rounded-full object-cover" />
    );
  }
  return (
    <span
      aria-hidden="true"
      className="bg-surface-dim text-foreground-secondary flex h-28 w-28 items-center justify-center rounded-full text-3xl"
    >
      {initials}
    </span>
  );
}
