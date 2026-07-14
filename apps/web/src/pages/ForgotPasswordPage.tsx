import { useAuthForgotPassword } from '@app/contracts';
import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';

import { Alert } from '../components/ui/alert';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { Field } from '../components/ui/field';
import { Input } from '../components/ui/input';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const forgot = useAuthForgotPassword();

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    forgot.mutate({ data: { email } });
  }

  return (
    <Card>
      <CardContent className="py-6">
        <h1 className="mb-1 text-xl font-bold text-brand-blue-deep">Forgot password</h1>
        {forgot.isSuccess ? (
          <>
            <Alert variant="success" role="status" className="mt-4">
              {forgot.data.message}
            </Alert>
            <p className="mt-5 text-sm">
              <Link to="/login" className="font-medium text-brand-blue hover:underline">
                Back to log in
              </Link>
            </p>
          </>
        ) : (
          <>
            <p className="mb-5 text-sm text-muted">
              Enter your email and we’ll send a reset link.
            </p>
            <form onSubmit={onSubmit} aria-label="forgot password form" className="space-y-4">
              <Field label="Email">
                <Input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </Field>
              <Button type="submit" isLoading={forgot.isPending} className="w-full">
                Send reset link
              </Button>
            </form>
            <p className="mt-5 text-sm">
              <Link to="/login" className="font-medium text-brand-blue hover:underline">
                Back to log in
              </Link>
            </p>
          </>
        )}
      </CardContent>
    </Card>
  );
}
