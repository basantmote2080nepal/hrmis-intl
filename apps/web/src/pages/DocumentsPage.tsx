/**
 * Documents: cursor-paginated list + upload (editor) + presigned download.
 * The content domain that also feeds the AI corpus. Copy this shape for a
 * file-backed list feature.
 */
import {
  documentsDownloadLink,
  getDocumentsListInfiniteQueryKey,
  useDocumentsCreate,
  useDocumentsDelete,
  useDocumentsListInfinite,
  type CursorPageDocumentRead,
} from '@app/contracts';
import { useQueryClient } from '@tanstack/react-query';
import { Download, FileText, Trash2, Upload } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { useAuth } from '../auth/AuthProvider';
import { Badge } from '../components/ui/badge';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogTitle,
  DialogTrigger,
} from '../components/ui/dialog';
import { EmptyState } from '../components/ui/empty-state';
import { Field } from '../components/ui/field';
import { Input } from '../components/ui/input';
import { PageHeader } from '../components/ui/page-header';
import { Skeleton } from '../components/ui/skeleton';
import { toast } from '../components/ui/toast';

function UploadDialog() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const create = useDocumentsCreate({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey: getDocumentsListInfiniteQueryKey() });
        toast.success('Document uploaded');
        setOpen(false);
      },
      onError: () => toast.error('Upload failed'),
    },
  });

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const file = form.get('file');
    if (!(file instanceof File) || file.size === 0) {
      toast.error('Choose a file');
      return;
    }
    create.mutate({
      data: {
        file,
        title: String(form.get('title') ?? ''),
        description: String(form.get('description') ?? ''),
        tags: String(form.get('tags') ?? ''),
      },
    });
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm">
          <Upload className="size-4" aria-hidden /> Upload
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Upload document</DialogTitle>
        <form onSubmit={handleSubmit} className="space-y-4">
          <Field label="Title">
            <Input name="title" required maxLength={300} />
          </Field>
          <Field label="Description">
            <Input name="description" maxLength={2000} />
          </Field>
          <Field label="Tags (comma-separated)">
            <Input name="tags" placeholder="finance, report" maxLength={500} />
          </Field>
          <Field label="File">
            <Input name="file" type="file" required />
          </Field>
          <DialogFooter>
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={create.isPending}>
              Upload
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

async function openDownload(documentId: string) {
  try {
    const { url } = await documentsDownloadLink(documentId, { attachment: false });
    window.open(url, '_blank', 'noopener');
  } catch {
    toast.error('Could not open the file');
  }
}

export function DocumentsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const canManage =
    user?.role === 'super_admin' ||
    user?.role === 'hr_manager' ||
    user?.role === 'ops_manager' ||
    user?.role === 'pro';
  const queryKey = getDocumentsListInfiniteQueryKey();

  const documents = useDocumentsListInfinite(
    { limit: 20 },
    {
      query: {
        initialPageParam: undefined,
        getNextPageParam: (lastPage: CursorPageDocumentRead) => lastPage.next_cursor ?? undefined,
      },
    },
  );

  const remove = useDocumentsDelete({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey });
        toast.success('Document deleted');
      },
      onError: () => toast.error('Delete failed'),
    },
  });

  const header = (
    <PageHeader
      title="Documents"
      description="Published files, searchable and available to the AI assistant."
      icon={FileText}
      actions={canManage ? <UploadDialog /> : undefined}
    />
  );

  if (documents.isPending) {
    return (
      <section aria-label="documents" className="mx-auto max-w-3xl">
        {header}
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full" />
          ))}
        </div>
      </section>
    );
  }
  if (documents.isError) {
    return (
      <section aria-label="documents" className="mx-auto max-w-3xl">
        {header}
        <p role="alert">Could not load documents.</p>
      </section>
    );
  }

  const items = documents.data.pages.flatMap((page) => page.items);

  return (
    <section aria-label="documents" className="mx-auto max-w-3xl">
      {header}
      {items.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents yet"
          description={canManage ? 'Upload the first document.' : 'Nothing published yet.'}
        />
      ) : (
        <div className="space-y-2">
          {items.map((doc) => (
            <Card key={doc.id} data-testid="document-row">
              <CardContent className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-fg">{doc.title}</p>
                  <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted">
                    <span>{new Date(doc.created_at).toLocaleDateString()}</span>
                    {doc.tags.map((tag) => (
                      <Badge key={tag} tone="neutral">
                        {tag}
                      </Badge>
                    ))}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void openDownload(doc.id)}
                    aria-label={`Download ${doc.title}`}
                  >
                    <Download className="size-4" aria-hidden />
                  </Button>
                  {canManage ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-danger hover:bg-danger-surface"
                      onClick={() => remove.mutate({ documentId: doc.id })}
                      aria-label={`Delete ${doc.title}`}
                    >
                      <Trash2 className="size-4" aria-hidden />
                    </Button>
                  ) : null}
                </div>
              </CardContent>
            </Card>
          ))}
          {documents.hasNextPage ? (
            <Button
              variant="secondary"
              size="sm"
              className="mt-3"
              onClick={() => void documents.fetchNextPage()}
              isLoading={documents.isFetchingNextPage}
            >
              Load more
            </Button>
          ) : null}
        </div>
      )}
    </section>
  );
}
