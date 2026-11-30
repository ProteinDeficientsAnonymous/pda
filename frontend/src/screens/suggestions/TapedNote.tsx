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
        className="bg-tape absolute -top-2 left-1/2 h-4 w-20 -translate-x-1/2 -rotate-2 rounded-sm [clip-path:polygon(0_0,4%_100%,8%_0,12%_100%,16%_0,20%_100%,24%_0,28%_100%,32%_0,36%_100%,40%_0,44%_100%,48%_0,52%_100%,56%_0,60%_100%,64%_0,68%_100%,72%_0,76%_100%,80%_0,84%_100%,88%_0,92%_100%,96%_0,100%_100%)]"
      />
      {children}
    </div>
  );
}
