import { toast } from 'sonner';

import { Button } from '@/components/ui/Button';

interface Props {
  path: string;
  label?: string;
  className?: string;
}

export function CopyLinkButton({ path, label = 'copy link', className }: Props) {
  async function copyLink() {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}${path}`);
      toast.success('link copied');
    } catch {
      toast.error("couldn't copy — try again");
    }
  }

  return (
    <Button
      variant="ghost"
      className={className}
      onClick={() => {
        void copyLink();
      }}
    >
      {label}
    </Button>
  );
}
