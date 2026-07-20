import { Badge } from '../../components/ui';
import { cn } from '../../lib/cn';

type BadgeTone = 'neutral' | 'primary' | 'success' | 'warning' | 'danger';

type Props = {
  label: string;
  value: string;
  valueTone?: 'default' | 'danger';
  badge?: { text: string; tone: BadgeTone };
  sublabel?: string;
  progress?: number;
};

export function MetricCard({ label, value, valueTone = 'default', badge, sublabel, progress }: Props) {
  return (
    <div className="rounded-lg border border-border bg-surface p-5">
      <p className="text-[13px] text-muted">{label}</p>
      <div className="mt-2 flex items-center gap-2">
        <span
          className={cn(
            'text-2xl font-medium',
            valueTone === 'danger' ? 'text-danger' : 'text-fg',
          )}
        >
          {value}
        </span>
        {badge ? <Badge tone={badge.tone}>{badge.text}</Badge> : null}
      </div>
      {sublabel ? <p className="mt-1 text-xs text-muted">{sublabel}</p> : null}
      {progress !== undefined ? (
        <div className="mt-3 h-[5px] overflow-hidden rounded-full bg-surface-2">
          <div
            className="h-full rounded-full bg-primary"
            style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
          />
        </div>
      ) : null}
    </div>
  );
}
