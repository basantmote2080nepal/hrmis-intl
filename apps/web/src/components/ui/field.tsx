import { cloneElement, isValidElement, useId, type ComponentPropsWithRef, type ReactElement } from 'react';

import { cn } from '../../lib/cn';

export function Label({ className, ...props }: ComponentPropsWithRef<'label'>) {
  return <label className={cn('text-sm font-medium text-brand-blue-deep', className)} {...props} />;
}

type ControlProps = { id?: string; 'aria-invalid'?: boolean };

type FieldProps = {
  label: string;
  hint?: string;
  error?: string;
  className?: string;
  children: ReactElement<ControlProps>;
};

/**
 * Labelled form control. Generates an id, wires <label htmlFor> to the cloned
 * child, so `getByLabelText(label)` resolves. Label text IS the accessible
 * name — keep the exact words the tests query.
 */
export function Field({ label, hint, error, className, children }: FieldProps) {
  const id = useId();
  const control = isValidElement(children)
    ? cloneElement(children, { id, 'aria-invalid': error ? true : undefined })
    : children;
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <Label htmlFor={id}>{label}</Label>
      {control}
      {hint && !error ? <p className="text-xs text-muted">{hint}</p> : null}
      {error ? <p className="text-xs text-danger">{error}</p> : null}
    </div>
  );
}
