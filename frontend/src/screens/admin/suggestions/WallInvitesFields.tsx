import { useRoles } from '@/api/roles';
import type { MemberSearchResult } from '@/api/userSearch';
import { MemberPicker } from '@/components/MemberPicker';
import { MembersMultiSelectFilter } from '@/screens/admin/MembersMultiSelectFilter';

interface Props {
  people: MemberSearchResult[];
  onPeople: (people: MemberSearchResult[]) => void;
  roleIds: Set<string>;
  onRoleIds: (ids: Set<string>) => void;
}

export function WallInvitesFields({ people, onPeople, roleIds, onRoleIds }: Props) {
  const { data: roles = [] } = useRoles();
  return (
    <>
      <MembersMultiSelectFilter
        label="roles"
        options={roles.map((r) => ({ value: r.id, label: r.name }))}
        selected={roleIds}
        onChange={onRoleIds}
        emptyLabel="no roles"
        manyLabel={(count) => `${String(count)} roles`}
      />
      <MemberPicker
        label="people"
        hint="everyone added gets a notification"
        selected={people}
        onChange={onPeople}
      />
    </>
  );
}
