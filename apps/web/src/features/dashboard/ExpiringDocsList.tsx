import type { ExpiringDocumentRead } from '@app/contracts';

import { Badge } from '../../components/ui';
import { DOCUMENT_TYPE_LABEL, expirySeverity } from '../../lib/jurisdiction';

const SEVERITY_TONE = { danger: 'danger', amber: 'warning', neutral: 'neutral' } as const;

function daysLabel(days: number): string {
  if (days < 0) return `${Math.abs(days)}d overdue`;
  return `${days}d`;
}

export function ExpiringDocsList({ documents }: { documents: ExpiringDocumentRead[] }) {
  if (documents.length === 0) {
    return <p className="px-1 py-6 text-center text-sm text-muted">No documents expiring soon.</p>;
  }
  return (
    <ul className="divide-y divide-border">
      {documents.map((doc, index) => {
        const severity = expirySeverity(doc.days_remaining);
        return (
          <li
            key={`${doc.employee_id}-${doc.document_type}-${index}`}
            className="flex items-center justify-between gap-3 py-3"
          >
            <div className="flex items-center gap-3">
              <Badge tone="primary">
                {DOCUMENT_TYPE_LABEL[doc.document_type] ?? doc.document_type}
              </Badge>
              <span className="text-sm text-fg">{doc.employee_name}</span>
            </div>
            <Badge tone={SEVERITY_TONE[severity]}>{daysLabel(doc.days_remaining)}</Badge>
          </li>
        );
      })}
    </ul>
  );
}
