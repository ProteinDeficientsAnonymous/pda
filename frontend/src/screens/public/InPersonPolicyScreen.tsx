import { useInPersonPolicy, useUpdateInPersonPolicy } from '@/api/content';
import { useAuthStore } from '@/auth/store';
import { EditableHtmlBlock } from '@/components/EditableHtmlBlock';
import { hasPermission, Permission } from '@/models/permissions';

import { ContentContainer, ContentError, ContentLoading } from './ContentContainer';

export default function InPersonPolicyScreen() {
  const { data, isPending, isError } = useInPersonPolicy();
  const user = useAuthStore((s) => s.user);
  const canEdit = hasPermission(user, Permission.EditInPersonPolicy);
  const update = useUpdateInPersonPolicy();

  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load the policy — try refreshing" />;

  return (
    <ContentContainer>
      <h1 className="mb-4 text-2xl font-medium tracking-tight">in-person policy</h1>
      <EditableHtmlBlock
        canEdit={canEdit}
        contentHtml={data.contentHtml}
        initialPm={data.contentPm}
        onSave={(contentPm) => update.mutateAsync(contentPm).then(() => undefined)}
        placeholder="in-person policy content"
      />
    </ContentContainer>
  );
}
