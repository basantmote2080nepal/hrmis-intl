/**
 * Protected group: THE auth guard + biometric foreground gate. Screens inside
 * never guard themselves. Brand colors on the chrome.
 */
import { Redirect, Tabs } from 'expo-router';
import { useEffect, useState } from 'react';
import { AppState, Button, Text, View } from 'react-native';

import { useAuth } from '../../src/lib/auth-context';
import {
  authenticateIfCapable,
  gateOnForeground,
  markBackgrounded,
} from '../../src/lib/biometric';

const BRAND_BLUE = '#1b4f9c';

export default function AppLayout() {
  const { user, isBootstrapping } = useAuth();
  const [locked, setLocked] = useState(false);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'background') {
        markBackgrounded();
      } else if (state === 'active') {
        void gateOnForeground().then((ok) => setLocked(!ok));
      }
    });
    return () => sub.remove();
  }, []);

  if (isBootstrapping) {
    return (
      <View style={{ flex: 1, justifyContent: 'center', alignItems: 'center' }}>
        <Text>Loading…</Text>
      </View>
    );
  }
  if (!user) {
    return <Redirect href="/(auth)/login" />;
  }
  if (locked) {
    return (
      <View style={{ flex: 1, justifyContent: 'center', alignItems: 'center', gap: 12 }}>
        <Text>Locked</Text>
        <Button
          title="Unlock"
          onPress={() => void authenticateIfCapable().then((ok) => setLocked(!ok))}
        />
      </View>
    );
  }
  return (
    <Tabs
      screenOptions={{
        headerShown: true,
        headerStyle: { backgroundColor: BRAND_BLUE },
        headerTintColor: '#ffffff',
        tabBarActiveTintColor: BRAND_BLUE,
      }}
    >
      <Tabs.Screen name="index" options={{ title: 'Home' }} />
      <Tabs.Screen name="documents" options={{ title: 'Documents' }} />
      <Tabs.Screen name="sessions" options={{ title: 'Sessions' }} />
    </Tabs>
  );
}
