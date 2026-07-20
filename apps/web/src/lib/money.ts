/* Money arrives from the API as a string of fils (minor units). Format for
   display as AED — never parse into a float for arithmetic. */

const FILS_PER_AED = 100;

export function formatFilsAsAed(fils: string): string {
  const parsed = Number(fils);
  if (!Number.isFinite(parsed)) return 'AED 0';
  const aed = Math.round(parsed / FILS_PER_AED);
  return `AED ${aed.toLocaleString('en-US')}`;
}
