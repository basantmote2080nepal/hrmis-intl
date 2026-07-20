import { useUsersUpdateMe } from '@app/contracts';
import { UserRound } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { useAuth } from '../auth/AuthProvider';
import { Avatar } from '../components/ui/avatar';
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
import { Field } from '../components/ui/field';
import { Input } from '../components/ui/input';
import { PageHeader } from '../components/ui/page-header';
import { toast } from '../components/ui/toast';

const ROLE_LABEL: Record<string, string> = {
  super_admin: 'Super Admin',
  hr_manager: 'HR Manager',
  ops_manager: 'Ops Manager',
  accounts: 'Accounts',
  supervisor: 'Supervisor',
  pro: 'PRO',
  employee: 'Employee',
  client_portal: 'Client Portal',
};

function EditProfileDialog({ fullName }: { fullName: string }) {
  const { refreshUser } = useAuth();
  const [open, setOpen] = useState(false);
  const update = useUsersUpdateMe({
    mutation: {
      onSuccess: async () => {
        await refreshUser();
        toast.success('Profile updated');
        setOpen(false);
      },
      onError: () => toast.error('Could not update profile'),
    },
  });

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    update.mutate({ data: { full_name: String(form.get('full_name') ?? '') } });
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm" variant="secondary">
          Edit profile
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Edit profile</DialogTitle>
        <form onSubmit={handleSubmit} className="space-y-4">
          <Field label="Full name">
            <Input name="full_name" defaultValue={fullName} required maxLength={200} />
          </Field>
          <DialogFooter>
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={update.isPending}>
              Save
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function MePage() {
  const { user } = useAuth();
  if (!user) {
    return null; // ProtectedRoute guarantees a user; satisfies narrowing
  }

  const displayName = user.full_name || user.email;

  return (
    <section aria-label="profile" className="mx-auto max-w-2xl">
      <PageHeader
        title="My profile"
        icon={UserRound}
        actions={<EditProfileDialog fullName={user.full_name} />}
      />
      <Card>
        <CardContent className="py-6">
          <div className="mb-6 flex items-center gap-4">
            <Avatar name={displayName} className="size-14 text-lg" />
            <div>
              <p className="text-lg font-semibold text-fg">{displayName}</p>
              {user.role ? (
                <Badge tone="primary" className="mt-1">
                  {ROLE_LABEL[user.role] ?? user.role}
                </Badge>
              ) : null}
            </div>
          </div>

          <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted">Email</dt>
              <dd data-testid="me-email" className="mt-0.5 text-sm text-fg">
                {user.email}
              </dd>
            </div>
            {user.employee_id ? (
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-muted">
                  Employee ID
                </dt>
                <dd className="mt-0.5 text-sm text-fg">{user.employee_id}</dd>
              </div>
            ) : null}
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted">
                Member since
              </dt>
              <dd className="mt-0.5 text-sm text-fg">
                {new Date(user.created_at).toLocaleDateString()}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>
    </section>
  );
}
