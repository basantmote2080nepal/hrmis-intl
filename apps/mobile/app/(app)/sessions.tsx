/**
 * Mirror of the web SessionsPage — cursor-paginated infinite list +
 * optimistic revoke. Reference for every list feature on mobile.
 */
import {
  getAuthSessionsListInfiniteQueryKey,
  useAuthSessionsListInfinite,
  useAuthSessionsRevoke,
  type CursorPageSessionRead,
} from '@app/contracts';
import { useQueryClient, type InfiniteData } from '@tanstack/react-query';
import { Button, FlatList, Text, View } from 'react-native';

type SessionsData = InfiniteData<CursorPageSessionRead>;

export default function SessionsScreen() {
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
    return <Text style={{ padding: 24 }}>Loading sessions…</Text>;
  }
  if (sessions.isError) {
    return <Text style={{ padding: 24, color: 'crimson' }}>Could not load sessions.</Text>;
  }

  const items = sessions.data.pages.flatMap((page) => page.items);

  return (
    <FlatList
      contentContainerStyle={{ padding: 24, gap: 12 }}
      data={items}
      keyExtractor={(item) => item.id}
      onEndReached={() => {
        if (sessions.hasNextPage && !sessions.isFetchingNextPage) {
          void sessions.fetchNextPage();
        }
      }}
      renderItem={({ item }) => (
        <View testID="session-row" style={{ borderWidth: 1, borderRadius: 8, padding: 12, gap: 6 }}>
          <Text>
            {item.user_agent || 'Unknown device'}
            {item.is_current ? ' (this device)' : ''}
          </Text>
          <Text>{new Date(item.created_at).toLocaleString()}</Text>
          {!item.is_current && (
            <Button title="Revoke" onPress={() => revoke.mutate({ sessionId: item.id })} />
          )}
        </View>
      )}
    />
  );
}
