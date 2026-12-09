import {
  createClient,
  type Session,
  type SupabaseClient,
} from '@supabase/supabase-js';

export const SUPABASE_STORAGE_KEY = 'belen-pilates-auth-session';

export type SupabasePublicConfig = {
  url: string;
  publishableKey: string;
};

export type BrowserSession = Session;
export type BrowserAuthClient = SupabaseClient;

export async function loadPublicConfig(): Promise<SupabasePublicConfig> {
  let response: Response;
  try {
    response = await fetch('/api/auth/config');
  } catch {
    throw new Error(
      'No se pudo conectar con la configuración de autenticación.',
    );
  }
  const payload = (await response.json().catch(() => null)) as {
    url?: string;
    publishableKey?: string;
    detail?: string;
  } | null;
  if (!response.ok || !payload?.url || !payload.publishableKey) {
    throw new Error(payload?.detail ?? 'La autenticación no está configurada.');
  }
  return {
    url: payload.url.replace(/\/$/, ''),
    publishableKey: payload.publishableKey,
  };
}

export function createSupabaseClient(
  config: SupabasePublicConfig,
): BrowserAuthClient {
  return createClient(config.url, config.publishableKey, {
    auth: {
      autoRefreshToken: true,
      detectSessionInUrl: false,
      persistSession: true,
      storage: window.sessionStorage,
      storageKey: SUPABASE_STORAGE_KEY,
    },
  });
}

function authError(error: { message: string; status?: number | undefined }) {
  if (error.status === 400) {
    return new Error('Correo electrónico o contraseña incorrectos.');
  }
  if (/fetch|network|offline/i.test(error.message)) {
    return new Error('El servicio de autenticación no está disponible.');
  }
  return new Error(error.message);
}

export async function getCurrentSession(
  client: BrowserAuthClient,
): Promise<BrowserSession | null> {
  const { data, error } = await client.auth.getSession();
  if (error) throw authError(error);
  return data.session;
}

export async function refreshSupabaseSession(
  client: BrowserAuthClient,
): Promise<BrowserSession> {
  const { data, error } = await client.auth.refreshSession();
  if (error) throw authError(error);
  if (!data.session) {
    throw new Error(
      'El servicio de autenticación devolvió una sesión incompleta.',
    );
  }
  return data.session;
}

export async function signInWithPassword(
  client: BrowserAuthClient,
  email: string,
  password: string,
): Promise<BrowserSession> {
  const { data, error } = await client.auth.signInWithPassword({
    email,
    password,
  });
  if (error) throw authError(error);
  if (!data.session) {
    throw new Error(
      'El servicio de autenticación devolvió una sesión incompleta.',
    );
  }
  return data.session;
}

export async function signOutSupabase(
  client: BrowserAuthClient,
): Promise<void> {
  const { error } = await client.auth.signOut({ scope: 'local' });
  if (error) throw authError(error);
}

export function subscribeToAuthChanges(
  client: BrowserAuthClient,
  callback: (event: string, session: BrowserSession | null) => void,
): () => void {
  const {
    data: { subscription },
  } = client.auth.onAuthStateChange(callback);
  return () => subscription.unsubscribe();
}
