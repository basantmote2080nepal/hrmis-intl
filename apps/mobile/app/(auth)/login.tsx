import { useAuthLogin } from '@app/contracts';
import { Link, router } from 'expo-router';
import { useState } from 'react';
import { Button, Text, TextInput, View } from 'react-native';

import { useAuth } from '../../src/lib/auth-context';

export default function LoginScreen() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const { markLoggedIn } = useAuth();

  const login = useAuthLogin({
    mutation: {
      onSuccess: async (pair) => {
        await markLoggedIn(pair);
        router.replace('/(app)');
      },
    },
  });

  return (
    <View style={{ flex: 1, justifyContent: 'center', padding: 24, gap: 12 }}>
      <Text style={{ fontSize: 24, fontWeight: '600' }}>Log in</Text>
      <TextInput
        testID="login-email"
        placeholder="Email"
        autoCapitalize="none"
        keyboardType="email-address"
        value={email}
        onChangeText={setEmail}
        style={{ borderWidth: 1, borderRadius: 8, padding: 12 }}
      />
      <TextInput
        testID="login-password"
        placeholder="Password"
        secureTextEntry
        value={password}
        onChangeText={setPassword}
        style={{ borderWidth: 1, borderRadius: 8, padding: 12 }}
      />
      <Button
        testID="login-submit"
        title={login.isPending ? 'Logging in…' : 'Log in'}
        disabled={login.isPending}
        onPress={() => login.mutate({ data: { email, password, client: 'mobile' } })}
      />
      {login.isError ? (
        <Text testID="login-error" style={{ color: 'crimson' }}>
          Invalid email or password.
        </Text>
      ) : null}
      <Link href="/(auth)/register">No account? Register</Link>
      <Link href="/(auth)/forgot-password">Forgot password?</Link>
    </View>
  );
}
