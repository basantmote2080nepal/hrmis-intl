/**
 * REFERENCE IMPLEMENTATION: cursor-paginated infinite list + optimistic
 * mutation with cancel/snapshot/rollback. Copy this shape for every list
 * feature in the product.
 */
import {
  getAuthSessionsListInfiniteQueryKey,
  useAuthSessionsListInfinite,
  useAuthSessionsRevoke,
  type CursorPageSessionRead,
} from '@app/contracts';
import { useQueryClient, type InfiniteData } from '@tanstack/react-query';
import { MonitorSmartphone } from 'lucide-react';

import { Badge } from '../components/ui/badge';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { PageHeader } from '../components/ui/page-header';
import { Skeleton } from '../components/ui/skeleton';

type SessionsData = InfiniteData<CursorPageSessionRead>;

export function SessionsPage() {
  const queryClient = useQueryClient();
  const queryKey = getAuthSessionsListInfiniteQueryKey();

  const sessions = useAuthSessionsListInfinite(
    { limit: 20 },
    {
      query: {
        initialPageParam: undefined,
        getNextPageParam: (lastPage: CursorPageSessionRead) =>
          lastPage.next_cursor ?? undefined,
      },
    },
  );

  const revoke = useAuthSessionsRevoke({
    mutation: {
      // Optimistic pattern: cancel → snapshot → mutate cache → rollback on error
      onMutate: async ({ sessionId }) => {
        await queryClient.cancelQueries({ queryKey });
        const previous = queryClient.getQueryData<SessionsData>(queryKey);
        queryClient.setQueryData<SessionsData>(queryKey, (data) =>
          data
            ? {
                ...data,
                pages: data.pages.map((page) => ({
                  ...page,
                  items: page.items.filter((s) => s.id !== sessionId),
                })),
              }
            : data,
        );
        return { previous };
      },
      onError: (_error, _vars, context) => {
        const ctx = context as { previous?: SessionsData } | undefined;
        if (ctx?.previous) {
          queryClient.setQueryData(queryKey, ctx.previous);
        }
      },
      onSettled: () => queryClient.invalidateQueries({ queryKey }),
    },
  });

  if (sessions.isPending) {
    return (
      <section aria-label="active sessions" className="mx-auto max-w-2xl">
        <PageHeader title="Active sessions" icon={MonitorSmartphone} />
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-16 w-full" />
          ))}
        </div>
      </section>
    );
  }
  if (sessions.isError) {
    return (
      <section aria-label="active sessions" className="mx-auto max-w-2xl">
        <PageHeader title="Active sessions" icon={MonitorSmartphone} />
        <p role="alert">Could not load sessions.</p>
      </section>
    );
  }

  const items = sessions.data.pages.flatMap((page) => page.items);

  return (
    <section aria-label="active sessions" className="mx-auto max-w-2xl">
      <PageHeader
        title="Active sessions"
        description="Devices currently signed in to your account."
        icon={MonitorSmartphone}
      />
      <div className="space-y-2">
        {items.map((session) => (
          <Card key={session.id} data-testid="session-row">
            <CardContent className="flex items-center justify-between gap-3 py-3">
              <div className="flex min-w-0 items-center gap-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-surface-2 text-muted">
                  <MonitorSmartphone className="size-4" aria-hidden />
                </span>
                <div className="min-w-0">
                  <p className="flex items-center gap-2 truncate text-sm font-medium text-fg">
                    <span className="truncate">{session.user_agent || 'Unknown device'}</span>
                    {session.is_current ? (
                      <Badge tone="success">
                        <strong>(this device)</strong>
                      </Badge>
                    ) : null}
                  </p>
                  <p className="text-xs text-muted">
                    {new Date(session.created_at).toLocaleString()}
                  </p>
                </div>
              </div>
              {!session.is_current && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => revoke.mutate({ sessionId: session.id })}
                  aria-label={`Revoke session ${session.id}`}
                  className="text-danger hover:bg-danger-surface"
                >
                  Revoke
                </Button>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
      {sessions.hasNextPage ? (
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          onClick={() => void sessions.fetchNextPage()}
          isLoading={sessions.isFetchingNextPage}
        >
          Load more
        </Button>
      ) : null}
    </section>
  );
}
