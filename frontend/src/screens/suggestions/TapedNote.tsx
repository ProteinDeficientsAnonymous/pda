import type { ReactNode } from 'react';

import { cn } from '@/utils/cn';

interface Props {
  children: ReactNode;
  className?: string;
  rotate?: string;
}

export function TapedNote({ children, className, rotate }: Props) {
  return (
    <div
      className={cn(
        'bg-paper border-paper-line relative rounded-md border p-4 shadow-(--shadow-sm)',
        rotate,
        className,
      )}
    >
      <span
        aria-hidden="true"
        className="bg-tape absolute -top-2 left-1/2 h-4 w-20 -translate-x-1/2 -rotate-2 rounded-sm [clip-path:polygon(0_0,100%_0,96%_25%,100%_50%,96%_75%,100%_100%,0_100%,4%_75%,0_50%,4%_25%)]"
      />
      {children}
    </div>
  );
}
