/** Client-side export of an Ask-database result table to CSV / XLSX / PDF.
 *  No server round-trip — the answer already carries the rows. */
import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';
import * as XLSX from 'xlsx';

type Cell = string | number | boolean | null;

function cell(value: Cell): string {
  return value === null || value === undefined ? '' : String(value);
}

/** RFC-4180-ish CSV: quote fields containing comma, quote, or newline. */
export function toCsv(columns: string[], rows: Cell[][]): string {
  const esc = (v: string) => (/[",\n\r]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  const head = columns.map((c) => esc(c)).join(',');
  const body = rows.map((row) => row.map((v) => esc(cell(v))).join(','));
  return [head, ...body].join('\r\n');
}

function slug(text: string): string {
  return (text.trim().slice(0, 40).replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'result')
    .toLowerCase();
}

function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function downloadCsv(question: string, columns: string[], rows: Cell[][]): void {
  const blob = new Blob([toCsv(columns, rows)], { type: 'text/csv;charset=utf-8;' });
  triggerDownload(blob, `${slug(question)}.csv`);
}

export function downloadXlsx(question: string, columns: string[], rows: Cell[][]): void {
  const sheet = XLSX.utils.aoa_to_sheet([columns, ...rows.map((r) => r.map(cell))]);
  const book = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(book, sheet, 'Result');
  const buffer = XLSX.write(book, { bookType: 'xlsx', type: 'array' }) as ArrayBuffer;
  triggerDownload(
    new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }),
    `${slug(question)}.xlsx`,
  );
}

export function downloadPdf(
  question: string,
  sourceName: string,
  sql: string | null,
  columns: string[],
  rows: Cell[][],
): void {
  const doc = new jsPDF({ orientation: columns.length > 4 ? 'landscape' : 'portrait' });
  doc.setFontSize(14);
  doc.text('Ask Database — Query Result', 14, 16);
  doc.setFontSize(10);
  doc.setTextColor(90);
  doc.text(doc.splitTextToSize(`Question: ${question}`, 180), 14, 24);
  doc.text(`Source: ${sourceName} · ${new Date().toLocaleString()}`, 14, 32);
  let startY = 38;
  if (sql) {
    doc.setFont('courier', 'normal');
    const sqlLines = doc.splitTextToSize(sql, 180);
    doc.text(sqlLines, 14, startY);
    startY += sqlLines.length * 5 + 4;
    doc.setFont('helvetica', 'normal');
  }
  autoTable(doc, {
    head: [columns],
    body: rows.map((r) => r.map(cell)),
    startY,
    styles: { fontSize: 8 },
    headStyles: { fillColor: [27, 79, 156] },
  });
  doc.save(`${slug(question)}.pdf`);
}
