import { toast } from 'sonner';

import { extractApiErrorOr } from '@/api/apiErrors';
import { type Member, useUpdateUser, useUsers } from '@/api/users';
import { Toggle } from '@/components/ui/Toggle';
import { useConfirm } from '@/components/ui/useConfirm';
import { ContentContainer, ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { formatPhone } from '@/utils/formatPhone';

import { MemberDetailHeader } from './MemberDetailHeader';
import { canPauseArchived, isGuidelinesPaused } from './memberPause';

export function ArchivedMemberDetail({ id }: { id: string }) {
  const { data = [], isPending, isError } = useUsers('archived');

  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load members — try refreshing" />;

  const member = data.find((m) => m.id === id);
  if (!member) return <ContentError message="member not found" />;

  return (
    <ContentContainer>
      <MemberDetailHeader member={member} />
      <ArchivedPauseSection member={member} />
    </ContentContainer>
  );
}

function ArchivedPauseSection({ member }: { member: Member }) {
  const update = useUpdateUser(member.id);
  const { confirm, element } = useConfirm();
  const pausable = canPauseArchived(member);

  async function onToggle(next: boolean) {
    const name = member.fullName || formatPhone(member.phoneNumber);
    const confirmed = await confirm(
      next
        ? {
            title: 'pause for guidelines violation?',
            message: `${name} won't be let back in, even with a new join request, until an admin lifts this.`,
            confirmLabel: 'pause',
            destructive: true,
          }
        : {
            title: 'lift guidelines pause?',
            message: `${name} stays archived, but a new join request can be approved. if they were a member before, they'd come back with an event rqmt pause.`,
            confirmLabel: 'lift pause',
          },
    );
    if (!confirmed) return;
    try {
      await update.mutateAsync({ guidelinesPaused: next });
      toast.success(next ? 'member paused ✓' : 'pause lifted ✓');
    } catch (err) {
      toast.error(extractApiErrorOr(err, "couldn't save changes — try again"));
    }
  }

  return (
    <section className="border-border bg-surface flex flex-col gap-2 rounded-lg border p-4">
      <Toggle
        label="guidelines violation pause"
        checked={isGuidelinesPaused(member)}
        onChange={(next) => void onToggle(next)}
        disabled={!pausable || update.isPending}
      />
      <p className="text-muted text-xs">
        {pausable
          ? "while this is on, a new join request from them can't be approved"
          : "they weren't a member when they were archived, so they can't be paused"}
      </p>
      {element}
    </section>
  );
}
