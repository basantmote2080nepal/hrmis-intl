import { authLogout, authRefresh, usersMe, type UserRead } from '@app/contracts';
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

import { setAccessToken, setOnSessionExpired } from '../api/client';

interface AuthContextValue {
  user: UserRead | null;
  /** true while the silent-refresh bootstrap runs on first load */
  isBootstrapping: boolean;
  markLoggedIn: (accessToken: string) => Promise<void>;
  /** re-fetch the current profile (after a self-service edit) */
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserRead | null>(null);
  const [isBootstrapping, setBootstrapping] = useState(true);
  const queryClient = useQueryClient();

  const markLoggedIn = useCallback(async (accessToken: string) => {
    setAccessToken(accessToken);
    setUser(await usersMe());
  }, []);

  const refreshUser = useCallback(async () => {
    setUser(await usersMe());
  }, []);

  const logout = useCallback(async () => {
    try {
      await authLogout({ client: 'web' });
    } catch {
      // Idempotent — a dead session is already logged out.
    }
    setAccessToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  // Bootstrap: the HttpOnly cookie may still hold a live session — try once.
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const pair = await authRefresh({ client: 'web' });
        if (!cancelled) {
          await markLoggedIn(pair.access_token);
        }
      } catch {
        // No live session — stay logged out.
      } finally {
        if (!cancelled) {
          setBootstrapping(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [markLoggedIn]);

  // Interceptor's last-resort handler: refresh failed mid-session.
  useEffect(() => {
    setOnSessionExpired(() => {
      setUser(null);
      queryClient.clear();
    });
    return () => setOnSessionExpired(null);
  }, [queryClient]);

  const value = useMemo(
    () => ({ user, isBootstrapping, markLoggedIn, refreshUser, logout }),
    [user, isBootstrapping, markLoggedIn, refreshUser, logout],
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
