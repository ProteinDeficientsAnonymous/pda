import type { SyntheticEvent } from 'react';
import { useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import {
  type AdminIdeaWall,
  useCreateIdeaWall,
  useSetWallInvites,
  useUpdateIdeaWall,
} from '@/api/ideaWallsAdmin';
import type { MemberSearchResult } from '@/api/userSearch';
import { Button } from '@/components/ui/Button';
import { DateTimePicker } from '@/components/ui/DateTimePicker';
import { Dialog } from '@/components/ui/Dialog';
import { Textarea } from '@/components/ui/Textarea';

import { WallInvitesFields } from './WallInvitesFields';

interface SavedWall {
  id: string;
  prompt: string;
  closesAt: string | null;
}

interface Props {
  open: boolean;
  onClose: () => void;
  existing?: AdminIdeaWall | undefined;
}

export function WallDialog(props: Props) {
  if (!props.open) return null;
  return <DialogBody key={props.existing?.id ?? 'new'} {...props} />;
}

function DialogBody({ open, onClose, existing }: Props) {
  const create = useCreateIdeaWall();
  const initialCloses = existing?.closesAt?.toISOString() ?? null;
  const [created, setCreated] = useState<SavedWall | null>(null);
  const saved: SavedWall | null = existing
    ? { id: existing.id, prompt: existing.prompt, closesAt: initialCloses }
    : created;
  const update = useUpdateIdeaWall(saved?.id ?? '');
  const [prompt, setPrompt] = useState(existing?.prompt ?? '');
  const [closesAt, setClosesAt] = useState<string | null>(initialCloses);
  const [people, setPeople] = useState<MemberSearchResult[]>(existing?.invitedUsers ?? []);
  const [roleIds, setRoleIds] = useState(new Set(existing?.invitedRoleIds ?? []));
  const [error, setError] = useState<string | null>(null);
  const [invitesUnsure, setInvitesUnsure] = useState(false);
  const setInvites = useSetWallInvites();
  const busy = create.isPending || update.isPending || setInvites.isPending;

  function invitesChanged(): boolean {
    const ids = (xs: Iterable<string>) => [...xs].sort().join();
    const before = existing ?? { invitedUsers: [], invitedRoleIds: [] };
    return (
      ids(people.map((p) => p.id)) !== ids(before.invitedUsers.map((p) => p.id)) ||
      ids(roleIds) !== ids(before.invitedRoleIds)
    );
  }

  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    setError(null);
    const trimmed = prompt.trim();
    if (!trimmed) {
      setError('prompt required');
      return;
    }
    try {
      let wallId = saved?.id;
      if (saved) {
        const patch: { prompt?: string; closes_at?: string | null } = {};
        if (trimmed !== saved.prompt) patch.prompt = trimmed;
        if (closesAt !== saved.closesAt) patch.closes_at = closesAt;
        if (Object.keys(patch).length > 0) await update.mutateAsync(patch);
        if (created) setCreated({ id: created.id, prompt: trimmed, closesAt });
      } else {
        wallId = (await create.mutateAsync({ prompt: trimmed, closes_at: closesAt })).id;
        // a retry after a failed invite save must not create a second wall
        setCreated({ id: wallId, prompt: trimmed, closesAt });
      }
      // a failed PUT may still have committed, so the baseline is unknown until one succeeds
      if (wallId && (invitesUnsure || invitesChanged())) {
        setInvitesUnsure(true);
        await setInvites.mutateAsync({
          wallId,
          userIds: people.map((p) => p.id),
          roleIds: [...roleIds],
        });
      }
      onClose();
    } catch (err) {
      setError(extractApiErrorOr(err, "couldn't save — try again"));
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title={existing ? 'edit wall' : 'new wall'}>
      <form onSubmit={(e) => void onSubmit(e)} className="flex flex-col gap-3">
        <Textarea
          label="prompt"
          value={prompt}
          onChange={(e) => {
            setPrompt(e.target.value);
          }}
          maxLength={300}
          rows={3}
        />
        <DateTimePicker
          label="closes"
          optional
          value={closesAt}
          onChange={setClosesAt}
          disablePast
        />
        {closesAt ? (
          <Button
            variant="ghost"
            type="button"
            onClick={() => {
              setClosesAt(null);
            }}
          >
            clear date
          </Button>
        ) : null}
        <WallInvitesFields
          people={people}
          onPeople={setPeople}
          roleIds={roleIds}
          onRoleIds={setRoleIds}
        />
        {error ? (
          <p role="alert" className="text-destructive text-sm">
            {error}
          </p>
        ) : null}
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={busy} type="button">
            cancel
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? 'saving…' : 'save'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
