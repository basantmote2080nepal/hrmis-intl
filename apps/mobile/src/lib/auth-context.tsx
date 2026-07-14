import { authLogout, usersMe, type TokenPair, type UserRead } from '@app/contracts';
import { useQueryClient } from '@tanstack/react-query';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import {
  refreshAccessToken,
  setAccessToken,
  setOnSessionExpired,
} from './api';
import { clearRefreshToken, loadRefreshToken, saveRefreshToken } from './auth-store';

interface AuthContextValue {
  user: UserRead | null;
  isBootstrapping: boolean;
  /** Call with the login response (client: "mobile" — refresh_token present). */
  markLoggedIn: (pair: TokenPair) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserRead | null>(null);
  const [isBootstrapping, setBootstrapping] = useState(true);
  const queryClient = useQueryClient();

  const markLoggedIn = useCallback(async (pair: TokenPair) => {
    setAccessToken(pair.access_token);
    if (pair.refresh_token) {
      await saveRefreshToken(pair.refresh_token);
    }
    setUser(await usersMe());
  }, []);

  const logout = useCallback(async () => {
    const stored = await loadRefreshToken();
    try {
      if (stored) {
        await authLogout({ refresh_token: stored, client: 'mobile' });
      }
    } catch {
      // Idempotent server-side; local cleanup matters more.
    }
    setAccessToken(null);
    await clearRefreshToken();
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  // Bootstrap: a stored refresh token may still be valid — try one rotation.
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        if (await loadRefreshToken()) {
          await refreshAccessToken();
          const me = await usersMe();
          if (!cancelled) {
            setUser(me);
          }
        }
      } catch {
        await clearRefreshToken();
      } finally {
        if (!cancelled) {
          setBootstrapping(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    setOnSessionExpired(() => {
      setUser(null);
      queryClient.clear();
    });
    return () => setOnSessionExpired(null);
  }, [queryClient]);

  const value = useMemo(
    () => ({ user, isBootstrapping, markLoggedIn, logout }),
    [user, isBootstrapping, markLoggedIn, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside <AuthProvider>');
  }
  return ctx;
}
