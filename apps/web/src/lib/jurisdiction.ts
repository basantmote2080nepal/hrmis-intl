import type { Jurisdiction } from '@app/contracts';

export const JURISDICTION_LABEL: Record<Jurisdiction, string> = {
  mainland_mohre: 'Mainland (MOHRE)',
  difc: 'DIFC',
  adgm: 'ADGM',
  freezone: 'Free Zone',
};

/** Days-remaining → severity, per the design (red ≤14, amber ≤30, else neutral). */
export function expirySeverity(daysRemaining: number): 'danger' | 'amber' | 'neutral' {
  if (daysRemaining <= 14) return 'danger';
  if (daysRemaining <= 30) return 'amber';
  return 'neutral';
}

export const DOCUMENT_TYPE_LABEL: Record<string, string> = {
  visa: 'Employment visa',
  emirates_id: 'Emirates ID',
  labour_card: 'Labour card',
  passport: 'Residence visa',
};
