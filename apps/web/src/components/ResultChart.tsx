/** Minimal horizontal bar chart for a query result — labels from the first
 *  text column, values from the first numeric column. SVG, no chart library. */
type Cell = string | number | boolean | null;

type Props = {
  columns: string[];
  rows: Cell[][];
};

function isNumeric(v: Cell | undefined): v is number {
  return typeof v === 'number' && Number.isFinite(v);
}

/** True when the result has a label column + a numeric column + 2–50 rows. */
export function isChartable(columns: string[], rows: Cell[][]): boolean {
  const first = rows[0];
  if (rows.length < 2 || rows.length > 50 || columns.length < 2 || !first) return false;
  const labelCol = first.findIndex((v) => typeof v === 'string');
  const valueCol = first.findIndex((v) => isNumeric(v));
  return labelCol !== -1 && valueCol !== -1 && labelCol !== valueCol;
}

export function ResultChart({ columns, rows }: Props) {
  const first = rows[0];
  if (!first) return null;
  const labelCol = first.findIndex((v) => typeof v === 'string');
  const valueCol = first.findIndex((v) => isNumeric(v));
  if (labelCol === -1 || valueCol === -1) return null;

  const data = rows.slice(0, 50).map((r) => {
    const v = r[valueCol];
    const label = r[labelCol];
    return { label: label == null ? '' : String(label), value: isNumeric(v) ? v : 0 };
  });
  const max = Math.max(...data.map((d) => d.value), 0) || 1;
  const rowH = 26;
  const labelW = 120;
  const barW = 320;
  const height = data.length * rowH + 8;

  return (
    <figure className="mt-2 overflow-x-auto rounded-md bg-surface-2 p-3">
      <figcaption className="mb-2 text-xs text-muted">
        {columns[valueCol]} by {columns[labelCol]}
      </figcaption>
      <svg
        width={labelW + barW + 60}
        height={height}
        role="img"
        aria-label={`Bar chart of ${columns[valueCol]} by ${columns[labelCol]}`}
      >
        {data.map((d, i) => {
          const w = Math.max(2, (d.value / max) * barW);
          const y = i * rowH + 4;
          return (
            <g key={d.label + i}>
              <text x={labelW - 6} y={y + 14} textAnchor="end" className="fill-fg text-[11px]">
                {d.label.length > 18 ? `${d.label.slice(0, 17)}…` : d.label}
              </text>
              <rect x={labelW} y={y + 4} width={w} height={14} rx={3} className="fill-brand-blue" />
              <text
                x={labelW + w + 6}
                y={y + 14}
                className="fill-muted text-[11px] tabular-nums"
                style={{ fontVariantNumeric: 'tabular-nums' }}
              >
                {d.value.toLocaleString()}
              </text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}
