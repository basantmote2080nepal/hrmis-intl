/** Ask AI — three role-scoped assistants (knowledge base · website · database),
 *  each answer with collapsible sources and an accuracy panel. */
import {
  documentsDownloadLink,
  useAiChat,
  useAiHistoryClear,
  useAiHistoryList,
  useAiSourcesList,
  type AnswerMetrics,
  type Citation,
  type SqlResult,
} from '@app/contracts';
import { useQueryClient } from '@tanstack/react-query';
import {
  ChevronDown,
  Code2,
  Database,
  Download,
  ExternalLink,
  FileText,
  Gauge,
  Globe,
  History,
  Send,
  Sparkles,
  TableIcon,
} from 'lucide-react';
import { useState } from 'react';

import { useAuth } from '../auth/AuthProvider';
import { isChartable, ResultChart } from '../components/ResultChart';
import { Alert } from '../components/ui/alert';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { PageHeader } from '../components/ui/page-header';
import { Select } from '../components/ui/select';
import { Table, TBody, TD, TH, THead, TR } from '../components/ui/table';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { downloadCsv, downloadPdf, downloadXlsx } from '../lib/export';
import { cn } from '../lib/cn';

type Scope = 'all' | 'web' | 'database';

type ChatEntry =
  | { role: 'user'; text: string }
  | {
      role: 'ai';
      text: string;
      citations: Citation[];
      metrics: AnswerMetrics;
      sql: string | null;
      result: SqlResult | null;
    };

const SCOPE_META: Record<
  Scope,
  { label: string; blurb: string; placeholder: string; empty: string; hint: string }
> = {
  all: {
    label: 'Ask AI',
    blurb: 'Answers drawn only from your published documents.',
    placeholder: 'Ask about your documents…',
    empty: 'Ask a question about your published documents.',
    hint: 'e.g. “What is the remote work policy?”',
  },
  web: {
    label: 'Ask the website',
    blurb: 'Answers drawn from a crawled public website.',
    placeholder: 'Ask about content on the website…',
    empty: 'Ask anything published on the crawled website.',
    hint: 'e.g. “What services are listed on the site?”',
  },
  database: {
    label: 'Ask the database',
    blurb: 'Live answers over a registered database — editors and admins only.',
    placeholder: 'Ask about records in the database…',
    empty: 'Ask a question the database can answer.',
    hint: 'e.g. “How many orders were placed last month?”',
  },
};

/** Only allow http(s) citation links to reach an href — blocks javascript:/data:. */
function safeHttpUrl(url: string): string | undefined {
  try {
    const parsed = new URL(url);
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') return url;
  } catch {
    return undefined;
  }
  return undefined;
}

const ENGINE_LABEL: Record<AnswerMetrics['engine'], string> = {
  knowledge_base: 'Knowledge base',
  website: 'Public website',
  database: 'Database',
};

/** Open a document citation via its presigned download URL. */
async function openDocumentDownload(documentId: string): Promise<void> {
  try {
    const { url } = await documentsDownloadLink(documentId, { attachment: false });
    window.open(url, '_blank', 'noopener');
  } catch {
    /* ignore — the citation just won't open */
  }
}

/** Map a cosine score to a label + colour; a live SQL answer has no score. */
function confidence(score: number | null | undefined): { label: string; hue: number; pct: number } {
  if (score === null || score === undefined) return { label: 'Live query', hue: 210, pct: 100 };
  const pct = Math.max(6, Math.min(100, ((score - 0.4) / 0.38) * 100));
  const hue = 30 + Math.max(0, Math.min(1, (score - 0.42) / 0.3)) * 115; // amber→green
  const label = score >= 0.6 ? 'High' : score >= 0.45 ? 'Medium' : 'Low';
  return { label, hue, pct };
}

function AccuracyPanel({ metrics }: { metrics: AnswerMetrics }) {
  const c = confidence(metrics.confidence);
  const isLive = metrics.confidence === null || metrics.confidence === undefined;
  return (
    <div data-testid="accuracy-panel" className="mt-2 rounded-md bg-surface-2 p-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-fg">{isLive ? 'Confidence' : 'Match confidence'}</span>
        <span className="font-mono text-xs font-semibold" style={{ color: `hsl(${c.hue} 55% 42%)` }}>
          {c.label}
          {!isLive ? ` · ${Math.round((metrics.confidence ?? 0) * 100)}%` : ''}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-border">
        <div
          className="h-full rounded-full transition-[width] duration-700"
          style={{ width: `${c.pct}%`, background: `hsl(${c.hue} 55% 44%)` }}
        />
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-2 text-center">
        <div>
          <dt className="text-[0.65rem] uppercase tracking-wide text-muted">Engine</dt>
          <dd className="mt-0.5 text-xs font-medium text-fg">{ENGINE_LABEL[metrics.engine]}</dd>
        </div>
        <div>
          <dt className="text-[0.65rem] uppercase tracking-wide text-muted">Sources</dt>
          <dd className="mt-0.5 font-mono text-xs font-medium text-fg">{metrics.sources}</dd>
        </div>
        <div>
          <dt className="text-[0.65rem] uppercase tracking-wide text-muted">
            {isLive ? 'Grounded' : 'Passages'}
          </dt>
          <dd className="mt-0.5 font-mono text-xs font-medium text-fg">
            {isLive ? (metrics.grounded ? 'Yes' : 'No') : metrics.retrieved}
          </dd>
        </div>
      </dl>
    </div>
  );
}

function CitationRow({ c }: { c: Citation }) {
  const webUrl = c.kind === 'web' && c.url ? safeHttpUrl(c.url) : undefined;
  const isDatabase = c.kind === 'database';
  return (
    <span
      data-testid="citation"
      className="flex items-center justify-between gap-2 rounded-md bg-surface-2 px-2 py-1"
    >
      <span className="flex min-w-0 items-center gap-1.5">
        {webUrl ? (
          <Globe className="size-3.5 shrink-0 text-muted" aria-hidden />
        ) : isDatabase ? (
          <Database className="size-3.5 shrink-0 text-muted" aria-hidden />
        ) : (
          <FileText className="size-3.5 shrink-0 text-muted" aria-hidden />
        )}
        <span className="truncate text-xs font-medium text-fg">{c.title}</span>
      </span>
      {webUrl ? (
        <a
          href={webUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="flex shrink-0 items-center gap-1 text-xs font-medium text-brand-blue hover:underline"
        >
          Visit
          <ExternalLink className="size-3" aria-hidden />
        </a>
      ) : isDatabase ? null : (
        <button
          type="button"
          onClick={() => void openDocumentDownload(c.document_id)}
          className="flex shrink-0 items-center gap-1 text-xs font-medium text-brand-blue hover:underline"
        >
          Open
          <Download className="size-3" aria-hidden />
        </button>
      )}
    </span>
  );
}

function ToggleChip({
  active,
  onClick,
  icon: Icon,
  children,
  testid,
}: {
  active: boolean;
  onClick: () => void;
  icon: typeof Gauge;
  children: React.ReactNode;
  testid: string;
}) {
  return (
    <button
      type="button"
      data-testid={testid}
      aria-expanded={active}
      onClick={onClick}
      className={cn(
        'flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors',
        active
          ? 'border-brand-blue/40 bg-brand-blue/10 text-brand-blue'
          : 'border-border bg-surface text-muted hover:text-fg',
      )}
    >
      <Icon className="size-3.5" aria-hidden />
      {children}
      <ChevronDown
        className={cn('size-3 transition-transform', active && 'rotate-180')}
        aria-hidden
      />
    </button>
  );
}

function Bubble({ entry }: { entry: ChatEntry }) {
  const [showSources, setShowSources] = useState(false);
  const [showAccuracy, setShowAccuracy] = useState(false);
  const [showResult, setShowResult] = useState(false);
  const [showChart, setShowChart] = useState(false);
  const isUser = entry.role === 'user';
  const hasResult = entry.role === 'ai' && entry.result != null && entry.result.rows.length > 0;
  const chartable =
    hasResult && entry.role === 'ai' && entry.result != null
      ? isChartable(entry.result.columns, entry.result.rows)
      : false;

  return (
    <div className={cn('flex', isUser ? 'justify-end' : 'justify-start')}>
      <div
        data-testid={`chat-${entry.role}`}
        className={cn(
          'max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed',
          isUser
            ? 'rounded-br-sm bg-brand-blue text-white'
            : 'rounded-bl-sm border border-border bg-surface text-fg',
        )}
      >
        <div className="whitespace-pre-wrap">{entry.text}</div>

        {entry.role === 'ai' && entry.sql ? (
          <div className="mt-2" data-testid="sql-panel">
            <div className="mb-1 flex items-center justify-between">
              <span className="flex items-center gap-1 text-xs font-medium text-muted">
                <Code2 className="size-3.5" aria-hidden />
                Generated SQL
              </span>
              <button
                type="button"
                onClick={() => void navigator.clipboard?.writeText(entry.sql ?? '')}
                className="text-xs font-medium text-brand-blue hover:underline"
              >
                Copy
              </button>
            </div>
            <pre className="overflow-x-auto rounded-md bg-ink p-3 font-mono text-xs text-white">
              {entry.sql}
            </pre>
          </div>
        ) : null}

        {entry.role === 'ai' ? (
          <>
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-border pt-2">
              {entry.citations.length > 0 ? (
                <ToggleChip
                  testid="sources-toggle"
                  active={showSources}
                  onClick={() => setShowSources((v) => !v)}
                  icon={FileText}
                >
                  Sources ({entry.citations.length})
                </ToggleChip>
              ) : null}
              <ToggleChip
                testid="accuracy-toggle"
                active={showAccuracy}
                onClick={() => setShowAccuracy((v) => !v)}
                icon={Gauge}
              >
                Accuracy
              </ToggleChip>
              {hasResult && entry.result ? (
                <ToggleChip
                  testid="result-toggle"
                  active={showResult}
                  onClick={() => setShowResult((v) => !v)}
                  icon={TableIcon}
                >
                  Result ({entry.result.rows.length})
                </ToggleChip>
              ) : null}
              {chartable ? (
                <ToggleChip
                  testid="chart-toggle"
                  active={showChart}
                  onClick={() => setShowChart((v) => !v)}
                  icon={Gauge}
                >
                  Chart
                </ToggleChip>
              ) : null}
            </div>

            {showSources && entry.citations.length > 0 ? (
              <div data-testid="sources-panel" className="mt-2 flex flex-col gap-1.5">
                {entry.citations.map((c) => (
                  <CitationRow key={c.document_id} c={c} />
                ))}
              </div>
            ) : null}

            {showAccuracy ? <AccuracyPanel metrics={entry.metrics} /> : null}

            {showResult && hasResult && entry.result ? (
              <div className="mt-2">
                <div className="overflow-x-auto rounded-md border border-border">
                  <Table>
                    <THead>
                      <TR>
                        {entry.result.columns.map((c) => (
                          <TH key={c}>{c}</TH>
                        ))}
                      </TR>
                    </THead>
                    <TBody>
                      {entry.result.rows.map((row, ri) => (
                        <TR key={ri}>
                          {row.map((v, ci) => (
                            <TD key={ci} className="tabular-nums">
                              {v === null ? '' : String(v)}
                            </TD>
                          ))}
                        </TR>
                      ))}
                    </TBody>
                  </Table>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {(['CSV', 'XLSX', 'PDF'] as const).map((fmt) => (
                    <Button
                      key={fmt}
                      variant="ghost"
                      size="sm"
                      data-testid={`download-${fmt.toLowerCase()}`}
                      onClick={() => {
                        const r = entry.result;
                        if (!r) return;
                        if (fmt === 'CSV') downloadCsv(entry.text, r.columns, r.rows);
                        else if (fmt === 'XLSX') downloadXlsx(entry.text, r.columns, r.rows);
                        else downloadPdf(entry.text, 'Database', entry.sql, r.columns, r.rows);
                      }}
                    >
                      <Download className="size-3.5" aria-hidden /> {fmt}
                    </Button>
                  ))}
                </div>
              </div>
            ) : null}

            {showChart && entry.result ? (
              <ResultChart columns={entry.result.columns} rows={entry.result.rows} />
            ) : null}
          </>
        ) : null}
      </div>
    </div>
  );
}

function ChatPanel({ scope }: { scope: Scope }) {
  const meta = SCOPE_META[scope];
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const [message, setMessage] = useState('');
  const [sourceId, setSourceId] = useState('');

  // Only the database tab needs the data-source list (editors/admins).
  const [showHistory, setShowHistory] = useState(false);
  const queryClient = useQueryClient();

  const sources = useAiSourcesList({ query: { enabled: scope === 'database' } });
  const history = useAiHistoryList(undefined, { query: { enabled: showHistory } });
  const clearHistory = useAiHistoryClear({
    mutation: { onSettled: () => queryClient.invalidateQueries() },
  });

  const chat = useAiChat({
    mutation: {
      onSuccess: (response) => {
        setEntries((prev) => [
          ...prev,
          {
            role: 'ai',
            text: response.answer,
            citations: response.citations,
            metrics: response.metrics,
            sql: response.sql ?? null,
            result: response.result ?? null,
          },
        ]);
        void queryClient.invalidateQueries(); // refresh history
      },
    },
  });

  const handleSend = () => {
    const trimmed = message.trim();
    if (!trimmed || chat.isPending) return;
    setEntries((prev) => [...prev, { role: 'user', text: trimmed }]);
    setMessage('');
    chat.mutate({
      data: { message: trimmed, scope, source_id: sourceId || undefined },
    });
  };

  return (
    <div className="flex flex-col">
      <div className="mb-3 flex items-center justify-between gap-2">
        <p className="text-sm text-muted">{meta.blurb}</p>
        <ToggleChip
          testid="history-toggle"
          active={showHistory}
          onClick={() => setShowHistory((v) => !v)}
          icon={History}
        >
          History
        </ToggleChip>
      </div>

      {showHistory ? (
        <div data-testid="history-panel" className="mb-3 rounded-md border border-border bg-surface-2 p-2">
          {(history.data?.items ?? []).length === 0 ? (
            <p className="px-2 py-3 text-center text-xs text-muted">No past questions yet.</p>
          ) : (
            <>
              <div className="flex flex-col gap-1">
                {(history.data?.items ?? []).map((h) => (
                  <button
                    key={h.id}
                    type="button"
                    onClick={() => {
                      setMessage(h.question);
                      setShowHistory(false);
                    }}
                    className="flex items-center gap-2 rounded px-2 py-1.5 text-left text-xs hover:bg-surface"
                  >
                    <span className="rounded bg-brand-blue/10 px-1.5 py-0.5 font-mono text-[0.6rem] uppercase text-brand-blue">
                      {h.scope}
                    </span>
                    <span className="truncate text-fg">{h.question}</span>
                  </button>
                ))}
              </div>
              <div className="mt-1 flex justify-end">
                <Button variant="ghost" size="sm" onClick={() => clearHistory.mutate()}>
                  Clear history
                </Button>
              </div>
            </>
          )}
        </div>
      ) : null}

      {scope === 'database' && (sources.data ?? []).length > 0 ? (
        <label className="mb-3 flex items-center gap-2 text-xs text-muted">
          <Database className="size-3.5" aria-hidden />
          Data source
          <Select
            aria-label="Data source"
            value={sourceId}
            onChange={(e) => setSourceId(e.target.value)}
            className="h-8 w-auto text-xs"
          >
            <option value="">Default</option>
            {(sources.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.dialect})
              </option>
            ))}
          </Select>
        </label>
      ) : null}

      <div className="mb-4 min-h-56 space-y-3">
        {entries.length === 0 && !chat.isPending ? (
          <div className="rounded-lg border border-dashed border-border bg-surface-2 px-4 py-10 text-center">
            <Sparkles className="mx-auto mb-2 size-6 text-brand-blue" aria-hidden />
            <p className="text-sm font-medium text-fg">{meta.empty}</p>
            <p className="mt-1 text-xs text-muted">{meta.hint}</p>
          </div>
        ) : null}

        {entries.map((entry, i) => (
          <Bubble key={i} entry={entry} />
        ))}

        {chat.isPending ? (
          <div className="flex justify-start">
            <div className="flex items-center gap-1.5 rounded-2xl rounded-bl-sm border border-border bg-surface px-4 py-3">
              <span className="size-2 animate-bounce rounded-full bg-muted [animation-delay:-0.2s]" />
              <span className="size-2 animate-bounce rounded-full bg-muted [animation-delay:-0.1s]" />
              <span className="size-2 animate-bounce rounded-full bg-muted" />
            </div>
          </div>
        ) : null}

        {chat.isError ? (
          <Alert variant="danger" role="alert">
            The assistant is unavailable right now (it may still be indexing).
          </Alert>
        ) : null}
      </div>

      <div className="sticky bottom-0 flex items-center gap-2 border-t border-border bg-bg py-3">
        <Input
          aria-label="Ask a question"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') handleSend();
          }}
          placeholder={meta.placeholder}
        />
        <Button onClick={handleSend} disabled={chat.isPending || !message.trim()}>
          <Send className="size-4" aria-hidden />
          Send
        </Button>
      </div>
    </div>
  );
}

export function AiChatPage() {
  const { user } = useAuth();
  const canAskDatabase = user?.role === 'admin' || user?.role === 'editor';

  return (
    <section aria-label="ai assistant" className="mx-auto flex h-full max-w-3xl flex-col">
      <PageHeader
        title="Ask AI"
        description="Ask across your documents, a crawled website, or a registered database."
        icon={Sparkles}
      />

      <Tabs defaultValue="all">
        <TabsList className="mb-4">
          <TabsTrigger value="all">
            <Sparkles className="size-4" aria-hidden />
            Ask AI
          </TabsTrigger>
          <TabsTrigger value="web">
            <Globe className="size-4" aria-hidden />
            Ask our website
          </TabsTrigger>
          {canAskDatabase ? (
            <TabsTrigger value="database">
              <Database className="size-4" aria-hidden />
              Ask database
            </TabsTrigger>
          ) : null}
        </TabsList>

        <TabsContent value="all">
          <ChatPanel scope="all" />
        </TabsContent>
        <TabsContent value="web">
          <ChatPanel scope="web" />
        </TabsContent>
        {canAskDatabase ? (
          <TabsContent value="database">
            <ChatPanel scope="database" />
          </TabsContent>
        ) : null}
      </Tabs>

      <p className="mt-2 text-xs text-muted">
        Inference runs on external providers during the pilot — do not paste confidential content.
      </p>
    </section>
  );
}
