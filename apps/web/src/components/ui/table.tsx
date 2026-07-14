import type { ComponentPropsWithRef } from 'react';

import { cn } from '../../lib/cn';

export function Table({ className, ...props }: ComponentPropsWithRef<'table'>) {
  return (
    <div className="w-full overflow-x-auto">
      <table className={cn('w-full border-collapse text-sm', className)} {...props} />
    </div>
  );
}

export function THead({ className, ...props }: ComponentPropsWithRef<'thead'>) {
  return (
    <thead
      className={cn('bg-surface-2 text-left text-xs font-semibold uppercase tracking-wide text-muted', className)}
      {...props}
    />
  );
}

export function TBody(props: ComponentPropsWithRef<'tbody'>) {
  return <tbody {...props} />;
}

export function TR({ className, ...props }: ComponentPropsWithRef<'tr'>) {
  return (
    <tr className={cn('border-b border-border last:border-0 hover:bg-surface-2/60', className)} {...props} />
  );
}

export function TH({ className, ...props }: ComponentPropsWithRef<'th'>) {
  return <th className={cn('px-3 py-2.5', className)} {...props} />;
}

export function TD({ className, ...props }: ComponentPropsWithRef<'td'>) {
  return <td className={cn('px-3 py-2.5 align-middle', className)} {...props} />;
}
