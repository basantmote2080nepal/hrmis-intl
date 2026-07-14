import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from '../../lib/cn';

type PageHeaderProps = {
  title: string;
  description?: string;
  icon?: LucideIcon;
  actions?: ReactNode;
  className?: string;
};

/** Page title block. `title` renders as the page <h1> (heading role + exact text). */
export function PageHeader({ title, description, icon: Icon, actions, className }: PageHeaderProps) {
  return (
    <div
      className={cn('mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between', className)}
    >
      <div className="flex items-center gap-3">
        {Icon ? (
          <span className="flex size-10 items-center justify-center rounded-lg bg-brand-blue/10 text-brand-blue">
            <Icon className="size-5" aria-hidden />
          </span>
        ) : null}
        <div>
          <h1 className="text-2xl font-bold text-brand-blue-deep">{title}</h1>
          {description ? <p className="mt-0.5 text-sm text-muted">{description}</p> : null}
        </div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}
