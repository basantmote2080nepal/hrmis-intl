import type { LabelValueRead } from '@app/contracts';

export function EosPanel({ rows }: { rows: LabelValueRead[] }) {
  return (
    <div className="flex flex-col gap-3">
      {rows.map((row) => (
        <div key={row.label} className="flex items-center justify-between gap-3">
          <span className="text-sm text-muted">{row.label}</span>
          <span className="text-sm font-medium text-fg">{row.value}</span>
        </div>
      ))}
    </div>
  );
}
