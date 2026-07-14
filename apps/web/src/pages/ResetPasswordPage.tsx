import { useAuthResetPassword } from '@app/contracts';
import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { Alert } from '../components/ui/alert';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { Field } from '../components/ui/field';
import { Input } from '../components/ui/input';

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const [password, setPassword] = useState('');
  const reset = useAuthResetPassword();

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    reset.mutate({ data: { token, new_password: password } });
  }

  return (
    <Card>
      <CardContent className="py-6">
        <h1 className="mb-1 text-xl font-bold text-brand-blue-deep">Choose a new password</h1>
        {!token ? (
          <Alert variant="warning" role="alert" className="mt-4">
            Missing reset token — follow the link from your email.
          </Alert>
        ) : reset.isSuccess ? (
          <>
            <Alert variant="success" role="status" className="mt-4">
              {reset.data.message}
            </Alert>
            <p className="mt-5 text-sm">
              <Link to="/login" className="font-medium text-brand-blue hover:underline">
                Log in
              </Link>
            </p>
          </>
        ) : (
          <form onSubmit={onSubmit} aria-label="reset password form" className="mt-4 space-y-4">
            <Field label="New password" hint="Minimum 8 characters.">
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
                autoComplete="new-password"
              />
            </Field>
            {reset.isError ? (
              <Alert variant="danger" role="alert">
                Reset link is invalid or expired.
              </Alert>
            ) : null}
            <Button type="submit" isLoading={reset.isPending} className="w-full">
              Reset password
            </Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
