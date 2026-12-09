import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { api } from '../api/client';
import { getAccessToken, setAccessToken } from './session';
import {
  createSupabaseClient,
  getCurrentSession,
  loadPublicConfig,
  refreshSupabaseSession,
  signInWithPassword,
  signOutSupabase,
  subscribeToAuthChanges,
  type BrowserAuthClient,
  type BrowserSession,
} from './supabase';

export type AuthActor = {
  email: string;
  role: 'administrator' | 'student';
  studentId: number | null;
  mustChangePassword: boolean;
};

type ContextValue = {
  status: 'loading' | 'signedOut' | 'authenticated';
  actor: AuthActor | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  changeInitialPassword: (password: string) => Promise<void>;
};

const AuthContext = createContext<ContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<ContextValue['status']>('loading');
  const [actor, setActor] = useState<AuthActor | null>(null);
  const clientRef = useRef<BrowserAuthClient | null>(null);
  const clientPromiseRef = useRef<Promise<BrowserAuthClient> | null>(null);

  const ensureClient = useCallback(() => {
    if (clientRef.current) return Promise.resolve(clientRef.current);
    if (!clientPromiseRef.current) {
      const pending = loadPublicConfig().then((config) => {
        const client = createSupabaseClient(config);
        clientRef.current = client;
        return client;
      });
      clientPromiseRef.current = pending;
      void pending.catch(() => {
        if (clientPromiseRef.current === pending) {
          clientPromiseRef.current = null;
        }
      });
    }
    return clientPromiseRef.current;
  }, []);

  const acceptSession = useCallback(async (next: BrowserSession) => {
    setAccessToken(next.access_token);
    const account = await api.authSession();
    setActor({
      email: account.email,
      role: account.role,
      studentId: account.studentId,
      mustChangePassword: account.mustChangePassword,
    });
    setStatus('authenticated');
  }, []);

  const clearSession = useCallback(() => {
    setActor(null);
    setAccessToken(null);
    setStatus('signedOut');
  }, []);

  useEffect(() => {
    let active = true;
    let unsubscribe: (() => void) | null = null;

    void ensureClient()
      .then(async (client) => {
        if (!active) return;
        unsubscribe = subscribeToAuthChanges(client, (event, session) => {
          if (!active) return;
          if (event === 'SIGNED_OUT') {
            clearSession();
          } else if (session) {
            setAccessToken(session.access_token);
          }
        });

        const session = await getCurrentSession(client);
        if (!active) return;
        if (session) {
          try {
            await acceptSession(session);
          } catch {
            await signOutSupabase(client).catch(() => undefined);
            if (active) clearSession();
          }
        } else {
          clearSession();
        }
      })
      .catch(() => {
        if (active) clearSession();
      });

    return () => {
      active = false;
      unsubscribe?.();
    };
  }, [acceptSession, clearSession, ensureClient]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      const client = clientRef.current ?? (await ensureClient());
      const next = await signInWithPassword(client, email.trim(), password);
      try {
        await acceptSession(next);
      } catch (cause) {
        await signOutSupabase(client).catch(() => undefined);
        clearSession();
        throw cause;
      }
    },
    [acceptSession, clearSession, ensureClient],
  );

  const signOut = useCallback(async () => {
    try {
      if (getAccessToken()) await api.signOut();
    } finally {
      const client = clientRef.current;
      try {
        if (client) await signOutSupabase(client);
      } finally {
        clearSession();
      }
    }
  }, [clearSession]);

  const changeInitialPassword = useCallback(
    async (password: string) => {
      const currentActor = actor;
      if (!currentActor) {
        throw new Error('Inicia sesión para continuar.');
      }

      await api.changeInitialPassword(password);
      const client = clientRef.current ?? (await ensureClient());

      try {
        let nextSession: BrowserSession;
        try {
          nextSession = await refreshSupabaseSession(client);
        } catch {
          nextSession = await signInWithPassword(
            client,
            currentActor.email,
            password,
          );
        }
        await acceptSession(nextSession);
      } catch (cause) {
        await signOutSupabase(client).catch(() => undefined);
        clearSession();
        throw cause;
      }
    },
    [acceptSession, actor, clearSession, ensureClient],
  );

  const value = useMemo(
    () => ({ status, actor, signIn, signOut, changeInitialPassword }),
    [actor, changeInitialPassword, signIn, signOut, status],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): ContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth debe usarse dentro de AuthProvider.');
  return context;
}
