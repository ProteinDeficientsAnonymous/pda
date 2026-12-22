import { cn } from '@/utils/cn';

export type ButtonVariant = 'primary' | 'secondary' | 'destructive' | 'ghost';

const VARIANTS: Record<ButtonVariant, string> = {
  primary: 'bg-brand-600 text-brand-on enabled:hover:bg-brand-700 disabled:bg-toggle-off',
  secondary:
    'bg-surface text-foreground border border-border-strong hover:bg-background disabled:opacity-50',
  destructive:
    'bg-surface text-destructive border border-destructive hover:bg-background disabled:opacity-50',
  ghost: 'text-foreground-secondary hover:bg-surface-dim disabled:opacity-50',
};

export function buttonClass(variant: ButtonVariant = 'primary', className?: string): string {
  return cn(
    'focus-visible:ring-brand-200 inline-flex h-10 items-center justify-center rounded-md px-4 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:cursor-not-allowed',
    VARIANTS[variant],
    className,
  );
}
