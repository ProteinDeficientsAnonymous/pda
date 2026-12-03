import { useId, useState } from 'react';

import { Toggle } from '@/components/ui/Toggle';

interface Props {
  checked: boolean;
  onChange: (checked: boolean) => void;
}

export function AnonymousToggle({ checked, onChange }: Props) {
  const hintId = useId();
  const tipId = useId();
  const [tipOpen, setTipOpen] = useState(false);

  return (
    <div>
      <Toggle
        label="keep it anonymous"
        checked={checked}
        onChange={onChange}
        describedBy={hintId}
      />
      <div className="relative flex items-center gap-1.5">
        <p id={hintId} className="text-muted text-xs">
          turn off to submit with your name
        </p>
        <button
          type="button"
          aria-label="what turning it off shares"
          aria-describedby={tipId}
          aria-expanded={tipOpen}
          onClick={() => {
            setTipOpen((open) => !open);
          }}
          onMouseEnter={() => {
            setTipOpen(true);
          }}
          onMouseLeave={() => {
            setTipOpen(false);
          }}
          onBlur={() => {
            setTipOpen(false);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') setTipOpen(false);
          }}
          className="text-muted focus-visible:ring-brand-300 inline-flex size-4 cursor-pointer items-center justify-center rounded-full border border-current text-[10px] leading-none focus-visible:ring-2 focus-visible:outline-none"
        >
          i
        </button>
        <p
          id={tipId}
          role="tooltip"
          hidden={!tipOpen}
          className="bg-foreground text-background absolute top-full left-0 z-10 mt-1 max-w-64 rounded-md px-2 py-1 text-xs shadow-(--shadow-sm)"
        >
          we'll include your name and profile information with this note
        </p>
      </div>
    </div>
  );
}
