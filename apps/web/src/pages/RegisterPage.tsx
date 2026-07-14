import { useAuthRegister } from '@app/contracts';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { Alert } from '../components/ui/alert';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { Field } from '../components/ui/field';
import { Input } from '../components/ui/input';

export function RegisterPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const navigate = useNavigate();

  const register = useAuthRegister({
    mutation: { onSuccess: () => navigate('/login') },
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    register.mutate({ data: { email, password } });
  }

  return (
    <Card>
      <CardContent className="py-6">
        <h1 className="mb-1 text-xl font-bold text-brand-blue-deep">Register</h1>
        <p className="mb-5 text-sm text-muted">Create your account.</p>
        <form onSubmit={onSubmit} aria-label="register form" className="space-y-4">
          <Field label="Email">
            <Input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </Field>
          <Field label="Password" hint="Minimum 8 characters.">
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
              autoComplete="new-password"
            />
          </Field>
          {register.isError ? (
            <Alert variant="danger" role="alert">
              Registration failed — email may already exist.
            </Alert>
          ) : null}
          <Button type="submit" isLoading={register.isPending} className="w-full">
            Create account
          </Button>
        </form>
        <p className="mt-5 text-sm text-muted">
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-brand-blue hover:underline">
            Log in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
