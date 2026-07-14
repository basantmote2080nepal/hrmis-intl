/** Admin: register external databases the Ask-database assistant may query,
 *  test connectivity, introspect schema, and "slice" which tables the AI sees. */
import {
  useAdminDataSourcesCreate,
  useAdminDataSourcesDelete,
  useAdminDataSourcesIntrospect,
  useAdminDataSourcesList,
  useAdminDataSourcesTest,
  useAdminDataSourcesUpdate,
  type DataSourceRead,
} from '@app/contracts';
import { useQueryClient } from '@tanstack/react-query';
import { Database, Plug, RefreshCw, Star, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Card, CardContent } from '../ui/card';
import { Field } from '../ui/field';
import { Input } from '../ui/input';
import { Select } from '../ui/select';
import { Skeleton } from '../ui/skeleton';
import { toast } from '../ui/toast';

const DIALECTS = ['postgres', 'mysql', 'mariadb', 'oracle', 'mssql', 'sqlite'] as const;

function SourceRow({ source, onChanged }: { source: DataSourceRead; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const test = useAdminDataSourcesTest({
    mutation: {
      onSuccess: () => toast.success(`${source.name}: connection OK`),
      onError: () => toast.error(`${source.name}: connection failed`),
    },
  });
  const introspect = useAdminDataSourcesIntrospect({
    mutation: {
      onSuccess: () => {
        toast.success(`${source.name}: schema refreshed`);
        onChanged();
      },
      onError: () => toast.error(`${source.name}: introspection failed`),
    },
  });
  const update = useAdminDataSourcesUpdate({
    mutation: { onSuccess: onChanged, onError: () => toast.error('Update failed') },
  });
  const remove = useAdminDataSourcesDelete({
    mutation: {
      onSuccess: () => {
        toast.success(`${source.name} removed`);
        onChanged();
      },
    },
  });

  const tables = Object.keys(source.schema_cache);
  const allowed = new Set(source.allowed_tables);

  const toggleTable = (table: string) => {
    const next = new Set(allowed);
    if (next.has(table)) next.delete(table);
    else next.add(table);
    update.mutate({ sourceId: source.id, data: { allowed_tables: [...next] } });
  };

  return (
    <div className="px-5 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <Database className="size-4 shrink-0 text-muted" aria-hidden />
          <div className="min-w-0">
            <p className="flex items-center gap-1.5 truncate text-sm font-medium text-fg">
              {source.name}
              {source.is_default ? (
                <Star className="size-3.5 fill-brand-blue text-brand-blue" aria-label="default" />
              ) : null}
            </p>
            <p className="truncate text-xs text-muted">
              {source.database}
              {source.host ? ` @ ${source.host}` : ''} · {tables.length} tables
            </p>
          </div>
          <Badge tone={source.enabled ? 'primary' : 'neutral'}>{source.dialect}</Badge>
        </div>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => test.mutate({ sourceId: source.id })} isLoading={test.isPending}>
            <Plug className="size-4" aria-hidden /> Test
          </Button>
          <Button variant="ghost" size="sm" onClick={() => introspect.mutate({ sourceId: source.id })} isLoading={introspect.isPending}>
            <RefreshCw className="size-4" aria-hidden /> Introspect
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setOpen((v) => !v)} disabled={tables.length === 0}>
            {open ? 'Hide tables' : 'Slice'}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => remove.mutate({ sourceId: source.id })}
            aria-label={`Delete ${source.name}`}
          >
            <Trash2 className="size-4 text-danger" aria-hidden />
          </Button>
        </div>
      </div>

      <div className="mt-2 flex flex-wrap gap-3 text-xs">
        <label className="flex items-center gap-1.5 text-muted">
          <input
            type="checkbox"
            checked={source.enabled}
            onChange={(e) => update.mutate({ sourceId: source.id, data: { enabled: e.target.checked } })}
          />
          Enabled
        </label>
        <label className="flex items-center gap-1.5 text-muted">
          <input
            type="checkbox"
            checked={source.is_default}
            onChange={(e) => update.mutate({ sourceId: source.id, data: { is_default: e.target.checked } })}
          />
          Default source
        </label>
      </div>

      {open ? (
        <div className="mt-3 rounded-md bg-surface-2 p-3">
          <p className="mb-2 text-xs text-muted">
            Tick the tables the assistant may query. None ticked = all tables visible.
          </p>
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
            {tables.map((table) => (
              <label key={table} className="flex items-center gap-1.5 text-xs text-fg">
                <input type="checkbox" checked={allowed.has(table)} onChange={() => toggleTable(table)} />
                <span className="truncate font-mono">{table}</span>
              </label>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function DataSourcesTab() {
  const queryClient = useQueryClient();
  const sources = useAdminDataSourcesList({ query: {} });
  const refresh = () => queryClient.invalidateQueries();
  const create = useAdminDataSourcesCreate({
    mutation: {
      onSuccess: () => {
        toast.success('Data source added');
        refresh();
      },
      onError: () => toast.error('Could not add data source'),
    },
  });

  const handleCreate = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const f = new FormData(event.currentTarget);
    const portRaw = String(f.get('port') ?? '');
    const schema = String(f.get('schema') ?? '').trim();
    create.mutate({
      data: {
        name: String(f.get('name') ?? ''),
        dialect: String(f.get('dialect') ?? 'postgres') as DataSourceRead['dialect'],
        host: String(f.get('host') ?? ''),
        port: portRaw ? Number(portRaw) : null,
        database: String(f.get('database') ?? ''),
        username: String(f.get('username') ?? ''),
        password: String(f.get('password') ?? ''),
        options: schema ? { schema } : {},
      },
    });
    event.currentTarget.reset();
  };

  const items = sources.data ?? [];

  return (
    <div className="space-y-5">
      <Card>
        <CardContent className="divide-y divide-border p-0">
          {sources.isLoading ? <Skeleton className="m-5 h-16" /> : null}
          {!sources.isLoading && items.length === 0 ? (
            <p className="px-5 py-4 text-sm text-muted">
              No data sources yet. Add one below — a bundled sample SQLite database is
              seeded by <span className="font-mono">task seed:sample-db</span>.
            </p>
          ) : null}
          {items.map((source) => (
            <SourceRow key={source.id} source={source} onChanged={refresh} />
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardContent>
          <p className="mb-3 text-sm font-medium text-fg">Add a data source</p>
          <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
            <Field label="Name">
              <Input name="name" required maxLength={120} placeholder="Analytics DB" />
            </Field>
            <Field label="Type">
              <Select name="dialect" defaultValue="postgres">
                {DIALECTS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Host">
              <Input name="host" placeholder="db.internal" />
            </Field>
            <Field label="Port">
              <Input name="port" type="number" min={1} max={65535} placeholder="5432" />
            </Field>
            <Field label="Database">
              <Input name="database" required placeholder="core / :memory:" />
            </Field>
            <Field label="Schema (optional)">
              <Input name="schema" placeholder="ai" />
            </Field>
            <Field label="Username">
              <Input name="username" autoComplete="off" placeholder="readonly" />
            </Field>
            <Field label="Password">
              <Input name="password" type="password" autoComplete="new-password" />
            </Field>
            <div className="sm:col-span-2">
              <Button type="submit" isLoading={create.isPending}>
                Add source
              </Button>
              <span className="ml-3 text-xs text-muted">
                Use a read-only account. Passwords are encrypted at rest and never shown again.
              </span>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
