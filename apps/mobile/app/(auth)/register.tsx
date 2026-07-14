import { useAuthRegister } from '@app/contracts';
import { router } from 'expo-router';
import { useState } from 'react';
import { Button, Text, TextInput, View } from 'react-native';

export default function RegisterScreen() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const register = useAuthRegister({
    mutation: { onSuccess: () => router.replace('/(auth)/login') },
  });

  return (
    <View style={{ flex: 1, justifyContent: 'center', padding: 24, gap: 12 }}>
      <Text style={{ fontSize: 24, fontWeight: '600' }}>Register</Text>
      <TextInput
        testID="register-email"
        placeholder="Email"
        autoCapitalize="none"
        keyboardType="email-address"
        value={email}
        onChangeText={setEmail}
        style={{ borderWidth: 1, borderRadius: 8, padding: 12 }}
      />
      <TextInput
        testID="register-password"
        placeholder="Password (min 8 chars)"
        secureTextEntry
        value={password}
        onChangeText={setPassword}
        style={{ borderWidth: 1, borderRadius: 8, padding: 12 }}
      />
      <Button
        testID="register-submit"
        title="Create account"
        disabled={register.isPending}
        onPress={() => register.mutate({ data: { email, password } })}
      />
      {register.isError ? (
        <Text style={{ color: 'crimson' }}>Registration failed — email may already exist.</Text>
      ) : null}
    </View>
  );
}
