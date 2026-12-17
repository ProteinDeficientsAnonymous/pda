import { type SyntheticEvent, useState } from 'react';

import { type Role, useCreateRole, useUpdateRole } from '@/api/roles';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { TextField } from '@/components/ui/TextField';
import { Permission } from '@/models/permissions';
import { extractApiError } from '@/utils/errors';

interface Props {
  open: boolean;
  onClose: () => void;
  initialRole: Role | null; // null = create, Role = edit
}

const PERMISSION_LABELS: Record<string, string> = {
  [Permission.ManageUsers]: 'manage users',
  [Permission.ManageRoles]: 'manage roles',
  [Permission.ViewAuditLog]: 'view audit log',
  [Permission.ApproveJoinRequests]: 'approve join requests',
  [Permission.ManageEvents]: 'manage events',
  [Permission.EditGuidelines]: 'edit guidelines',
  [Permission.EditFaq]: 'edit faq',
  [Permission.EditInPersonPolicy]: 'edit in-person policy',
  [Permission.EditHomepage]: 'edit homepage',
  [Permission.EditJoinQuestions]: 'edit join questions',
  [Permission.EditSpeechTemplate]: 'edit event speech template',
  [Permission.ManageSurveys]: 'manage surveys',
  [Permission.ManageSuggestions]: 'manage suggestions',
  [Permission.ManageEventPlanning]: 'manage event planning',
  [Permission.ViewEventPlanning]: 'view event planning',
  [Permission.TagOfficialEvent]: 'tag official events',
  [Permission.TagClubEvent]: 'tag club events',
  [Permission.SendEventUpdates]: 'send event updates',
  [Permission.ManageDocuments]: 'manage documents',
  [Permission.ImportPayments]: 'import payments',
  [Permission.SendEmailBlast]: 'send email blasts to all members',
};

export function RoleFormDialog({ open, onClose, initialRole: role }: Props) {
  const isEdit = role !== null;
  const readOnly = role?.isDefault ?? false;
  const createRole = useCreateRole();
  const updateRole = useUpdateRole(role?.id ?? '');
  const pending = createRole.isPending || updateRole.isPending;

  const [name, setName] = useState(role?.name ?? '');
  const [permissions, setPermissions] = useState<string[]>(role?.permissions ?? []);
  const [formError, setFormError] = useState<string | null>(null);

  function toggle(key: string) {
    setPermissions((prev) => (prev.includes(key) ? prev.filter((p) => p !== key) : [...prev, key]));
  }

  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    setFormError(null);
    const trimmedName = name.trim();
    if (!trimmedName) {
      setFormError('role name is required');
      return;
    }
    try {
      if (role) {
        await updateRole.mutateAsync({ name: trimmedName, permissions });
      } else {
        await createRole.mutateAsync({ name: trimmedName, permissions });
      }
      onClose();
    } catch (err) {
      setFormError(extractApiError(err, 'something went wrong — try again'));
    }
  }

  const title = readOnly ? 'view role' : isEdit ? 'edit role' : 'create role';

  return (
    <Dialog open={open} onClose={onClose} title={title}>
      <form
        onSubmit={(e) => {
          void onSubmit(e);
        }}
        className="flex flex-col gap-4"
      >
        <TextField
          label="name"
          value={name}
          maxLength={40}
          disabled={readOnly}
          placeholder="e.g. greeter"
          onChange={(e) => {
            setName(e.target.value);
          }}
        />
        {readOnly ? <p className="text-muted -mt-2 text-xs">built-in role — view only</p> : null}

        <fieldset className="flex flex-col gap-2" disabled={readOnly}>
          <legend className="mb-1 text-sm font-medium">permissions</legend>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {Object.entries(PERMISSION_LABELS).map(([key, label]) => (
              <label key={key} className="text-foreground flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={permissions.includes(key)}
                  disabled={readOnly}
                  onChange={() => {
                    toggle(key);
                  }}
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>

        {formError ? (
          <p role="alert" className="text-destructive text-sm break-words">
            {formError}
          </p>
        ) : null}

        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={pending}>
            {readOnly ? 'close' : 'cancel'}
          </Button>
          {readOnly ? null : (
            <Button type="submit" disabled={pending}>
              {pending ? 'saving…' : isEdit ? 'save' : 'create'}
            </Button>
          )}
        </div>
      </form>
    </Dialog>
  );
}
