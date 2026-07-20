import {
  getNotificationsListInfiniteQueryKey,
  getNotificationsUnreadCountQueryKey,
  useNotificationsListInfinite,
  useNotificationsMarkAllRead,
  useNotificationsMarkRead,
  type CursorPageNotificationRead,
} from '@app/contracts';
import { useQueryClient } from '@tanstack/react-query';
import { BellRing } from 'lucide-react';

import { Badge, Button, Card, CardContent, PageHeader, Skeleton } from '../../components/ui';

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const listKey = getNotificationsListInfiniteQueryKey();
  const countKey = getNotificationsUnreadCountQueryKey();

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: listKey });
    void queryClient.invalidateQueries({ queryKey: countKey });
  };

  const notifications = useNotificationsListInfinite(
    { limit: 20 },
    {
      query: {
        initialPageParam: undefined,
        getNextPageParam: (last: CursorPageNotificationRead) => last.next_cursor ?? undefined,
      },
    },
  );
  const markRead = useNotificationsMarkRead({ mutation: { onSuccess: invalidate } });
  const markAll = useNotificationsMarkAllRead({ mutation: { onSuccess: invalidate } });

  if (notifications.isPending) {
    return (
      <>
        <PageHeader title="Notifications" icon={BellRing} />
        <Skeleton className="h-40 w-full" />
      </>
    );
  }

  const items = notifications.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <>
      <PageHeader
        title="Notifications"
        icon={BellRing}
        actions={
          items.some((n) => !n.is_read) ? (
            <Button variant="secondary" size="sm" onClick={() => markAll.mutate()}>
              Mark all read
            </Button>
          ) : undefined
        }
      />
      {items.length === 0 ? (
        <p className="text-sm text-muted">You're all caught up.</p>
      ) : (
        <div className="space-y-2">
          {items.map((n) => (
            <Card key={n.id}>
              <CardContent className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="flex items-center gap-2 text-sm font-medium text-fg">
                    <span className="truncate">{n.title}</span>
                    {!n.is_read ? <Badge tone="primary">New</Badge> : null}
                  </p>
                  <p className="truncate text-xs text-muted">{n.body}</p>
                </div>
                {!n.is_read ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => markRead.mutate({ notificationId: n.id })}
                  >
                    Mark read
                  </Button>
                ) : null}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {notifications.hasNextPage ? (
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          onClick={() => void notifications.fetchNextPage()}
          isLoading={notifications.isFetchingNextPage}
        >
          Load more
        </Button>
      ) : null}
    </>
  );
}
