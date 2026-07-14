import { useAuthForgotPassword } from '@app/contracts';
import { useState } from 'react';
import { Button, Text, TextInput, View } from 'react-native';

export default function ForgotPasswordScreen() {
  const [email, setEmail] = useState('');
  const forgot = useAuthForgotPassword();

  return (
    <View style={{ flex: 1, justifyContent: 'center', padding: 24, gap: 12 }}>
      <Text style={{ fontSize: 24, fontWeight: '600' }}>Forgot password</Text>
      {forgot.isSuccess ? (
        <Text>{forgot.data.message}</Text>
      ) : (
        <>
          <TextInput
            placeholder="Email"
            autoCapitalize="none"
            keyboardType="email-address"
            value={email}
            onChangeText={setEmail}
            style={{ borderWidth: 1, borderRadius: 8, padding: 12 }}
          />
          <Button
            title="Send reset link"
            disabled={forgot.isPending}
            onPress={() => forgot.mutate({ data: { email } })}
          />
        </>
      )}
    </View>
  );
}
