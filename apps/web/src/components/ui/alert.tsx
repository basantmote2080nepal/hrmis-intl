import { cva, type VariantProps } from 'class-variance-authority';
import type { ComponentPropsWithRef } from 'react';

import { cn } from '../../lib/cn';

const alertVariants = cva('rounded-md border px-4 py-3 text-sm', {
  variants: {
    variant: {
      info: 'border-brand-blue/25 bg-brand-blue/5 text-fg',
      warning: 'border-warning/30 bg-warning-surface text-fg',
      danger: 'border-danger/30 bg-danger-surface text-fg',
      success: 'border-success/30 bg-success-surface text-fg',
    },
  },
  defaultVariants: { variant: 'info' },
});

type AlertProps = ComponentPropsWithRef<'div'> & VariantProps<typeof alertVariants>;

/** Callout / inline notice. Pass role + data-testid through as needed. */
export function Alert({ className, variant, ...props }: AlertProps) {
  return <div className={cn(alertVariants({ variant }), className)} {...props} />;
}
