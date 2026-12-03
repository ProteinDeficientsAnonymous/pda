import { useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';

import { extractApiErrorOr } from '@/api/apiErrors';
import { type AdminIdeaWall, useAdminIdeaWalls, useCloseIdeaWall } from '@/api/ideaWallsAdmin';
import { Button } from '@/components/ui/Button';
import { useConfirm } from '@/components/ui/useConfirm';
import { ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { formatEventTime } from '@/utils/datetime';

import { RecapEditorDialog } from './RecapEditorDialog';
import { WallDialog } from './WallDialog';

function metaLine(w: AdminIdeaWall): string {
  const when = w.closesAt
    ? `${w.isOpen ? 'closes' : 'closed'} ${formatEventTime(w.closesAt, 'MMM d, h:mm a').toLowerCase()}`
    : 'no close date';
  const notes = `${String(w.noteCount)} ${w.noteCount === 1 ? 'note' : 'notes'}`;
  const hidden = w.hiddenCount > 0 ? ` · ${String(w.hiddenCount)} hidden` : '';
  return `${when} · ${notes}${hidden}`;
}

interface RowProps {
  wall: AdminIdeaWall;
  onEdit: (w: AdminIdeaWall) => void;
  onClose: (w: AdminIdeaWall) => void;
  onRecap: (w: AdminIdeaWall) => void;
}

function Row({ wall, onEdit, onClose, onRecap }: RowProps) {
  return (
    <li className="border-border flex items-start justify-between gap-3 rounded-md border p-4">
      <div>
        <p className="text-sm">{wall.prompt}</p>
        <p className="text-muted mt-1 text-xs">{metaLine(wall)}</p>
      </div>
      <div className="flex shrink-0 gap-2">
        <Link to={`/walls/${wall.id}`} className="text-sm underline">
          open wall
        </Link>
        <Button
          variant="secondary"
          onClick={() => {
            onEdit(wall);
          }}
        >
          edit
        </Button>
        {wall.isOpen ? (
          <Button
            variant="secondary"
            onClick={() => {
              onClose(wall);
            }}
          >
            close now
          </Button>
        ) : (
          <Button
            variant="secondary"
            onClick={() => {
              onRecap(wall);
            }}
          >
            {wall.recap ? 'edit recap' : 'post recap'}
          </Button>
        )}
      </div>
    </li>
  );
}

export function WallsAdminList() {
  const { data: walls = [], isPending, isError } = useAdminIdeaWalls();
  const close = useCloseIdeaWall();
  const { confirm, element: confirmElement } = useConfirm();
  const [dialog, setDialog] = useState<{ existing?: AdminIdeaWall } | null>(null);
  const [recapFor, setRecapFor] = useState<AdminIdeaWall | null>(null);

  async function askClose(w: AdminIdeaWall) {
    const ok = await confirm({
      title: 'close wall',
      message: `close "${w.prompt}" now? people on it won't be able to post or +1.`,
      confirmLabel: 'yes, close',
      destructive: true,
    });
    if (!ok) return;
    try {
      await close.mutateAsync(w.id);
      toast.success('wall closed');
    } catch (err) {
      toast.error(extractApiErrorOr(err, "couldn't close — try again"));
    }
  }

  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load walls — try refreshing" />;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <Button
          onClick={() => {
            setDialog({});
          }}
        >
          new wall
        </Button>
      </div>
      {walls.length === 0 ? <p className="text-muted text-sm">no walls yet</p> : null}
      <ul className="flex flex-col gap-3">
        {walls.map((w) => (
          <Row
            key={w.id}
            wall={w}
            onEdit={(wall) => {
              setDialog({ existing: wall });
            }}
            onClose={(wall) => void askClose(wall)}
            onRecap={setRecapFor}
          />
        ))}
      </ul>
      {recapFor ? (
        <RecapEditorDialog
          open
          target={{ kind: 'wall', id: recapFor.id, recap: recapFor.recap }}
          onClose={() => {
            setRecapFor(null);
          }}
        />
      ) : null}
      <WallDialog
        open={dialog !== null}
        existing={dialog?.existing}
        onClose={() => {
          setDialog(null);
        }}
      />
      {confirmElement}
    </div>
  );
}
