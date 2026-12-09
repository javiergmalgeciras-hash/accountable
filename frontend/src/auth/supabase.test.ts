import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  createSupabaseClient,
  getCurrentSession,
  loadPublicConfig,
  refreshSupabaseSession,
  signInWithPassword,
  signOutSupabase,
  SUPABASE_STORAGE_KEY,
  type BrowserAuthClient,
} from './supabase';

const config = {
  url: 'https://auth.example.test',
  publishableKey: 'sb_publishable_test',
};
const clients: BrowserAuthClient[] = [];

function client() {
  const instance = createSupabaseClient(config);
  clients.push(instance);
  return instance;
}

function response(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function authPayload(overrides: Record<string, unknown> = {}) {
  return {
    access_token: 'access-test',
    refresh_token: 'refresh-test',
    token_type: 'bearer',
    expires_in: 3600,
    user: {
      id: '00000000-0000-4000-8000-000000000001',
      aud: 'authenticated',
      role: 'authenticated',
      email: 'ana@example.test',
      app_metadata: { provider: 'email', providers: ['email'] },
      user_metadata: {},
      created_at: '2026-01-01T00:00:00.000Z',
    },
    ...overrides,
  };
}

describe('cliente oficial de Supabase Auth', () => {
  afterEach(() => {
    clients.forEach((instance) => instance.auth.stopAutoRefresh());
    clients.length = 0;
    window.sessionStorage.clear();
    vi.unstubAllGlobals();
  });

  it('carga solo la configuración publicable del backend', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({
        url: 'https://auth.example.test/',
        publishableKey: 'sb_publishable_test',
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(loadPublicConfig()).resolves.toEqual(config);
    expect(fetchMock).toHaveBeenCalledWith('/api/auth/config');
  });

  it('inicia sesión mediante el SDK y deja la sesión limitada a esta pestaña', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(authPayload()));
    vi.stubGlobal('fetch', fetchMock);
    const now = Math.floor(Date.now() / 1000);
    const instance = client();

    const session = await signInWithPassword(
      instance,
      'ana@example.test',
      'password',
    );

    expect(session.access_token).toBe('access-test');
    expect(session.refresh_token).toBe('refresh-test');
    expect(session.expires_at).toBeGreaterThanOrEqual(now + 3599);
    expect(fetchMock).toHaveBeenCalledWith(
      'https://auth.example.test/auth/v1/token?grant_type=password',
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({ apikey: 'sb_publishable_test' }),
      }),
    );
    expect(
      JSON.parse(fetchMock.mock.calls[0]?.[1].body as string),
    ).toMatchObject({
      email: 'ana@example.test',
      password: 'password',
    });
    expect(
      JSON.parse(window.sessionStorage.getItem(SUPABASE_STORAGE_KEY) ?? '{}')
        .access_token,
    ).toBe('access-test');
    await expect(getCurrentSession(instance)).resolves.toMatchObject({
      access_token: 'access-test',
      refresh_token: 'refresh-test',
    });
  });

  it('renueva la sesión mediante el SDK oficial de Supabase', async () => {
    const refreshed = authPayload({ access_token: 'refreshed-access-test' });
    const refreshSession = vi.fn().mockResolvedValue({
      data: { session: refreshed },
      error: null,
    });
    const instance = {
      auth: { refreshSession },
    } as unknown as BrowserAuthClient;

    await expect(refreshSupabaseSession(instance)).resolves.toMatchObject({
      access_token: 'refreshed-access-test',
    });
    expect(refreshSession).toHaveBeenCalledOnce();
  });

  it('traduce credenciales inválidas y errores de conexión', async () => {
    const instance = client();
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          response(
            { code: 'invalid_credentials', msg: 'Invalid login credentials' },
            400,
          ),
        ),
    );
    await expect(
      signInWithPassword(instance, 'bad@example.test', 'bad'),
    ).rejects.toThrow('Correo electrónico o contraseña incorrectos.');

    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(new Error('Failed to fetch')),
    );
    await expect(
      signInWithPassword(instance, 'ana@example.test', 'password'),
    ).rejects.toThrow('El servicio de autenticación no está disponible.');
  });

  it('cierra localmente la sesión y borra la credencial persistida', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(authPayload())));
    const instance = client();
    await signInWithPassword(instance, 'ana@example.test', 'password');
    expect(window.sessionStorage.getItem(SUPABASE_STORAGE_KEY)).not.toBeNull();

    await signOutSupabase(instance);

    expect(window.sessionStorage.getItem(SUPABASE_STORAGE_KEY)).toBeNull();
  });

  it('expone errores útiles cuando falta configuración o no está disponible el backend', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({}, 503)));
    await expect(loadPublicConfig()).rejects.toThrow(
      'La autenticación no está configurada.',
    );

    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    await expect(loadPublicConfig()).rejects.toThrow(
      'No se pudo conectar con la configuración de autenticación.',
    );
  });
});
