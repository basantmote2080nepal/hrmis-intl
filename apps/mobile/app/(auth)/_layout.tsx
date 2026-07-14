import { Redirect, Stack } from 'expo-router';

import { useAuth } from '../../src/lib/auth-context';

export default function AuthLayout() {
  const { user, isBootstrapping } = useAuth();
  if (!isBootstrapping && user) {
    return <Redirect href="/(app)" />;
  }
  return <Stack screenOptions={{ headerShown: true }} />;
}
