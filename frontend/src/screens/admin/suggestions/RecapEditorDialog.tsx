import type { SyntheticEvent } from 'react';
import { useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import { type Recap, RECAP_STATUS_LABELS, type RecapStatus } from '@/api/suggestions';
import { useSaveRecap } from '@/api/suggestionsAdmin';
import { SortableList } from '@/components/SortableList';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { TextField } from '@/components/ui/TextField';

export interface RecapTarget {
  kind: 'question' | 'wall';
  id: string;
  recap: Recap | null;
}

interface Props {
  open: boolean;
  onClose: () => void;
  target: RecapTarget;
}

interface Row {
  id: string;
  text: string;
  status: RecapStatus;
}

const MAX_ITEMS = 50;

const STATUS_OPTIONS = Object.entries(RECAP_STATUS_LABELS).map(([value, label]) => ({
  value,
  label,
}));

export function RecapEditorDialog(props: Props) {
  if (!props.open) return null;
  return <DialogBody key={props.target.id} {...props} />;
}

function DialogBody({ open, onClose, target }: Props) {
  const save = useSaveRecap();
  const [intro, setIntro] = useState(target.recap?.intro ?? '');
  const [rows, setRows] = useState<Row[]>(() =>
    (target.recap?.items ?? []).map((i) => ({ ...i, id: crypto.randomUUID() })),
  );
  const [error, setError] = useState<string | null>(null);

  function close() {
    if (!save.isPending) onClose();
  }

  function patchRow(id: string, patch: Partial<Row>) {
    setRows((rs) => rs.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  }

  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    setError(null);
    if (rows.some((r) => !r.text.trim())) {
      setError('add some text to each item');
      return;
    }
    try {
      await save.mutateAsync({
        ...(target.kind === 'wall' ? { wall_id: target.id } : { question_id: target.id }),
        intro: intro.trim(),
        items: rows.map((r) => ({ text: r.text.trim(), status: r.status })),
      });
      onClose();
    } catch (err) {
      setError(extractApiErrorOr(err, "couldn't save — try again"));
    }
  }

  return (
    <Dialog open={open} onClose={close} title={target.recap ? 'edit recap' : 'post recap'}>
      <form onSubmit={(e) => void onSubmit(e)} className="flex flex-col gap-3">
        <Textarea
          label="intro (optional)"
          value={intro}
          onChange={(e) => {
            setIntro(e.target.value);
          }}
          maxLength={1000}
          rows={3}
        />
        <SortableList
          items={rows}
          ariaLabel="recap items"
          onReorder={(ids) => {
            setRows((rs) => ids.flatMap((id) => rs.filter((r) => r.id === id)));
          }}
          renderItem={(r) => {
            const n = rows.findIndex((x) => x.id === r.id) + 1;
            return (
              <div className="flex items-end gap-2">
                <TextField
                  label={`item ${String(n)}`}
                  hideLabel
                  value={r.text}
                  maxLength={300}
                  onChange={(e) => {
                    patchRow(r.id, { text: e.target.value });
                  }}
                />
                <Select
                  label={`status ${String(n)}`}
                  hideLabel
                  value={r.status}
                  options={STATUS_OPTIONS}
                  onChange={(e) => {
                    patchRow(r.id, { status: e.target.value as RecapStatus });
                  }}
                />
                <Button
                  variant="ghost"
                  type="button"
                  aria-label={`remove item ${String(n)}`}
                  onClick={() => {
                    setRows((rs) => rs.filter((x) => x.id !== r.id));
                  }}
                >
                  remove
                </Button>
              </div>
            );
          }}
        />
        <div>
          <Button
            variant="secondary"
            type="button"
            disabled={rows.length >= MAX_ITEMS}
            onClick={() => {
              setRows((rs) => [...rs, { id: crypto.randomUUID(), text: '', status: 'thinking' }]);
            }}
          >
            add item
          </Button>
        </div>
        {error ? (
          <p role="alert" className="text-destructive text-sm">
            {error}
          </p>
        ) : null}
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={save.isPending} type="button">
            cancel
          </Button>
          <Button type="submit" disabled={save.isPending || rows.length === 0}>
            {save.isPending ? 'posting…' : 'post'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
