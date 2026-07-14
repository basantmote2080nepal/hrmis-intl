import { useAuthLogin } from '@app/contracts';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { useAuth } from '../auth/AuthProvider';
import { Alert } from '../components/ui/alert';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { Field } from '../components/ui/field';
import { Input } from '../components/ui/input';

export function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const { markLoggedIn } = useAuth();
  const navigate = useNavigate();

  const login = useAuthLogin({
    mutation: {
      onSuccess: async (pair) => {
        await markLoggedIn(pair.access_token);
        navigate('/me');
      },
    },
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    login.mutate({ data: { email, password, client: 'web' } });
  }

  return (
    <Card>
      <CardContent className="py-6">
        <h1 className="mb-1 text-xl font-bold text-brand-blue-deep">Log in</h1>
        <p className="mb-5 text-sm text-muted">Sign in to your account.</p>
        <form onSubmit={onSubmit} aria-label="login form" className="space-y-4">
          <Field label="Email">
            <Input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </Field>
          <Field label="Password">
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="current-password"
            />
          </Field>
          {login.isError ? (
            <Alert variant="danger" role="alert">
              Invalid email or password.
            </Alert>
          ) : null}
          <Button type="submit" isLoading={login.isPending} className="w-full">
            Log in
          </Button>
        </form>
        <div className="mt-5 flex items-center justify-between text-sm">
          <Link to="/forgot-password" className="font-medium text-brand-blue hover:underline">
            Forgot password?
          </Link>
          <Link to="/register" className="font-medium text-brand-blue hover:underline">
            Create account
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
