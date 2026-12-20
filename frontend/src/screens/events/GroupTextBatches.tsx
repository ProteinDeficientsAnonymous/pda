import { useState } from 'react';

import { buttonClass } from '@/components/ui/buttonClass';
import { TextField } from '@/components/ui/TextField';
import { Toggle } from '@/components/ui/Toggle';
import { buildSmsUri, DEFAULT_BATCH_SIZE, type PhoneBatch } from '@/utils/groupText';

interface SplitOptionsProps {
  split: boolean;
  onSplitChange: (split: boolean) => void;
  sizeInput: string;
  onSizeInputChange: (value: string) => void;
}

export function SplitOptions({
  split,
  onSplitChange,
  sizeInput,
  onSizeInputChange,
}: SplitOptionsProps) {
  return (
    <div className="mt-3 flex flex-col gap-2">
      <Toggle label="split into smaller texts" checked={split} onChange={onSplitChange} />
      {split && (
        <TextField
          label="people per text"
          // Not type="number": a focused one steps on wheel/arrow keys (issue 1264).
          type="text"
          inputMode="numeric"
          placeholder={String(DEFAULT_BATCH_SIZE)}
          value={sizeInput}
          onChange={(e) => {
            onSizeInputChange(e.target.value.replace(/\D/g, ''));
          }}
          hint="sms group texts usually cap at 20 — some carriers at 10"
        />
      )}
    </div>
  );
}

export function BatchLinks({ batches }: { batches: PhoneBatch[] }) {
  const [sent, setSent] = useState<Set<number>>(() => new Set());

  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {batches.map((b) => {
        const range = `${String(b.start)}–${String(b.end)}`;
        return (
          <a
            key={b.start}
            href={buildSmsUri(b.phones) ?? undefined}
            onClick={() => {
              setSent((prev) => new Set(prev).add(b.start));
            }}
            aria-label={`text ${range}`}
            className={buttonClass(sent.has(b.start) ? 'secondary' : 'primary')}
          >
            {sent.has(b.start) ? `${range} ✓` : `text ${range}`}
          </a>
        );
      })}
    </div>
  );
}
