/** Home: signed-in landing screen. Copy this shape for a real feature screen. */
import { Button, ScrollView, Text, View } from 'react-native';

import { useAuth } from '../../src/lib/auth-context';

export default function HomeScreen() {
  const { user, logout } = useAuth();

  return (
    <ScrollView contentContainerStyle={{ padding: 16, gap: 12 }}>
      <Text style={{ fontSize: 20, fontWeight: '700', color: '#0e2a55' }}>
        Welcome{user?.full_name ? `, ${user.full_name}` : ''}
      </Text>
      <Text testID="me-email">{user?.email}</Text>
      <View style={{ gap: 6 }}>
        <Text style={{ color: '#5b6b7d' }}>
          You are signed in. The auth reference flow (login, sessions, biometric gate) is wired end
          to end — copy its shape to add your first feature.
        </Text>
      </View>
      <Button testID="logout" title="Log out" onPress={() => void logout()} />
    </ScrollView>
  );
}
