/** Documents: cursor-paginated list, tap to open the presigned download. */
import { documentsDownloadLink, useDocumentsListInfinite, type CursorPageDocumentRead } from '@app/contracts';
import * as WebBrowser from 'expo-web-browser';
import { FlatList, Pressable, Text, View } from 'react-native';

async function openDocument(documentId: string) {
  const { url } = await documentsDownloadLink(documentId, { attachment: false });
  await WebBrowser.openBrowserAsync(url);
}

export default function DocumentsScreen() {
  const documents = useDocumentsListInfinite(
    { limit: 20 },
    {
      query: {
        initialPageParam: undefined,
        getNextPageParam: (lastPage: CursorPageDocumentRead) => lastPage.next_cursor ?? undefined,
      },
    },
  );

  if (documents.isPending) {
    return <Text style={{ padding: 24 }}>Loading documents…</Text>;
  }
  if (documents.isError) {
    return <Text style={{ padding: 24, color: 'crimson' }}>Could not load documents.</Text>;
  }

  const items = documents.data.pages.flatMap((page) => page.items);

  return (
    <FlatList
      testID="documents-list"
      contentContainerStyle={{ padding: 16, gap: 10 }}
      data={items}
      keyExtractor={(item) => item.id}
      ListEmptyComponent={<Text>Nothing published yet.</Text>}
      onEndReached={() => {
        if (documents.hasNextPage && !documents.isFetchingNextPage) {
          void documents.fetchNextPage();
        }
      }}
      renderItem={({ item }) => (
        <Pressable
          testID="document-row"
          onPress={() => void openDocument(item.id)}
          style={{
            borderWidth: 1,
            borderColor: '#d7dfeb',
            borderRadius: 8,
            padding: 12,
            gap: 4,
            backgroundColor: '#fff',
          }}
        >
          <Text style={{ fontWeight: '600' }}>{item.title}</Text>
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <Text style={{ color: '#5b6b7d' }}>
              {new Date(item.created_at).toLocaleDateString()}
            </Text>
            {item.tags.length > 0 ? (
              <Text style={{ color: '#5b6b7d' }}>{item.tags.join(', ')}</Text>
            ) : null}
          </View>
        </Pressable>
      )}
    />
  );
}
