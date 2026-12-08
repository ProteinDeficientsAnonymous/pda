import { useId } from 'react';

import { Toggle } from '@/components/ui/Toggle';

interface Props {
  checked: boolean;
  onChange: (checked: boolean) => void;
}

export function AnonymousToggle({ checked, onChange }: Props) {
  const hintId = useId();

  return (
    <div>
      <Toggle
        label="keep it anonymous"
        checked={checked}
        onChange={onChange}
        describedBy={hintId}
        className="justify-start"
      />
      <p id={hintId} className="text-muted text-xs">
        when toggled off, we'll submit with your name and profile
      </p>
    </div>
  );
}
