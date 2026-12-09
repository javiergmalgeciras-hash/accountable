import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getAccessToken, setAccessToken } from './session';
import type { BrowserSession } from './supabase';

const mocks = vi.hoisted(() => ({
  authSession: vi.fn(),
  signOut: vi.fn(),
  changeInitialPassword: vi.fn(),
  loadPublicConfig: vi.fn(),
  createSupabaseClient: vi.fn(),
  getCurrentSession: vi.fn(),
  refreshSupabaseSession: vi.fn(),
  signInWithPassword: vi.fn(),
  signOutSupabase: vi.fn(),
  subscribeToAuthChanges: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: mocks }));
vi.mock('./supabase', () => ({
  loadPublicConfig: mocks.loadPublicConfig,
  createSupabaseClient: mocks.createSupabaseClient,
  getCurrentSession: mocks.getCurrentSession,
  refreshSupabaseSession: mocks.refreshSupabaseSession,
  signInWithPassword: mocks.signInWithPassword,
  signOutSupabase: mocks.signOutSupabase,
  subscribeToAuthChanges: mocks.subscribeToAuthChanges,
}));

import { AuthProvider, useAuth } from './AuthProvider';

const session = {
  access_token: 'access-test',
  refresh_token: 'refresh-test',
  token_type: 'bearer',
  expires_in: 3600,
  expires_at: Math.floor(Date.now() / 1000) + 3600,
  user: {
    id: '00000000-0000-4000-8000-000000000001',
    aud: 'authenticated',
    role: 'authenticated',
    email: 'ana@example.test',
    app_metadata: {},
    user_metadata: {},
    created_at: '2026-01-01T00:00:00.000Z',
  },
};
const client = {};
let authChangeCallback:
  ((event: string, session: BrowserSession | null) => void) | undefined;

function Harness() {
  const auth = useAuth();
  return (
    <div>
      <output>{auth.status}</output>
      <output>{auth.actor?.role ?? 'sin actor'}</output>
      <output>
        {auth.actor?.mustChangePassword ? 'cambio pendiente' : 'normal'}
      </output>
      <button
        onClick={() =>
          void auth
            .signIn(' ana@example.test ', 'temporal')
            .catch(() => undefined)
        }
      >
        Entrar
      </button>
      <button onClick={() => void auth.signOut()}>Salir</button>
      <button
        onClick={() =>
          void auth.changeInitialPassword('nueva-clave').catch(() => undefined)
        }
      >
        Cambiar clave
      </button>
    </div>
  );
}

function mount() {
  return render(
    <AuthProvider>
      <Harness />
    </AuthProvider>,
  );
}

describe('AuthProvider', () => {
  beforeEach(() => {
    mocks.authSession.mockReset();
    mocks.signOut.mockReset().mockResolvedValue(undefined);
    mocks.changeInitialPassword
      .mockReset()
      .mockResolvedValue({ mustChangePassword: false });
    mocks.loadPublicConfig.mockReset().mockResolvedValue({
      url: 'https://auth.example.test',
      publishableKey: 'public',
    });
    mocks.createSupabaseClient.mockReset().mockReturnValue(client);
    mocks.getCurrentSession.mockReset().mockResolvedValue(null);
    mocks.refreshSupabaseSession.mockReset().mockResolvedValue(session);
    mocks.signInWithPassword.mockReset().mockResolvedValue(session);
    mocks.signOutSupabase.mockReset().mockResolvedValue(undefined);
    authChangeCallback = undefined;
    mocks.subscribeToAuthChanges
      .mockReset()
      .mockImplementation((_client, callback) => {
        authChangeCallback = callback;
        return vi.fn();
      });
  });

  afterEach(() => {
    setAccessToken(null);
  });

  it('inicia como visitante sin una sesión guardada', async () => {
    mount();

    expect(await screen.findByText('signedOut')).toBeInTheDocument();
    expect(mocks.getCurrentSession).toHaveBeenCalledWith(client);
    expect(mocks.authSession).not.toHaveBeenCalled();
  });

  it('valida con el backend la sesión del SDK y conserva el token para la pestaña', async () => {
    mocks.authSession.mockResolvedValue({
      email: 'ana@example.test',
      role: 'student',
      studentId: 7,
      mustChangePassword: true,
    });
    mount();
    await screen.findByText('signedOut');

    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));

    expect(await screen.findByText('student')).toBeInTheDocument();
    expect(screen.getByText('cambio pendiente')).toBeInTheDocument();
    expect(mocks.signInWithPassword).toHaveBeenCalledWith(
      client,
      'ana@example.test',
      'temporal',
    );
    expect(mocks.authSession).toHaveBeenCalledOnce();
    expect(getAccessToken()).toBe('access-test');
  });

  it('rechaza una sesión si el backend no la acepta y limpia la sesión del SDK', async () => {
    mocks.authSession.mockRejectedValue(new Error('401'));
    mount();
    await screen.findByText('signedOut');
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));

    await waitFor(() =>
      expect(screen.getByText('signedOut')).toBeInTheDocument(),
    );
    expect(getAccessToken()).toBeNull();
    expect(mocks.signOutSupabase).toHaveBeenCalledWith(client);
  });

  it('revoca la sesión en el backend y limpia el estado del SDK al salir', async () => {
    mocks.authSession.mockResolvedValue({
      email: 'admin@example.test',
      role: 'administrator',
      studentId: null,
      mustChangePassword: false,
    });
    mount();
    await screen.findByText('signedOut');
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));
    await screen.findByText('administrator');
    fireEvent.click(screen.getByRole('button', { name: 'Salir' }));

    expect(await screen.findByText('signedOut')).toBeInTheDocument();
    expect(mocks.signOut).toHaveBeenCalledOnce();
    expect(mocks.signOutSupabase).toHaveBeenCalledWith(client);
    expect(getAccessToken()).toBeNull();
  });

  it('refresca y vuelve a validar la sesión tras cambiar la contraseña inicial', async () => {
    mocks.authSession
      .mockResolvedValueOnce({
        email: 'ana@example.test',
        role: 'student',
        studentId: 7,
        mustChangePassword: true,
      })
      .mockResolvedValueOnce({
        email: 'ana@example.test',
        role: 'student',
        studentId: 7,
        mustChangePassword: false,
      });
    mocks.refreshSupabaseSession.mockResolvedValue({
      ...session,
      access_token: 'refreshed-access-test',
    });
    mount();
    await screen.findByText('signedOut');
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));
    await screen.findByText('cambio pendiente');
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar clave' }));

    expect(await screen.findByText('normal')).toBeInTheDocument();
    expect(mocks.changeInitialPassword).toHaveBeenCalledWith('nueva-clave');
    expect(mocks.refreshSupabaseSession).toHaveBeenCalledWith(client);
    expect(mocks.authSession).toHaveBeenCalledTimes(2);
    expect(getAccessToken()).toBe('refreshed-access-test');
  });

  it('reautentica con la nueva contraseña si Supabase ya invalidó el refresh token', async () => {
    mocks.authSession
      .mockResolvedValueOnce({
        email: 'ana@example.test',
        role: 'student',
        studentId: 7,
        mustChangePassword: true,
      })
      .mockResolvedValueOnce({
        email: 'ana@example.test',
        role: 'student',
        studentId: 7,
        mustChangePassword: false,
      });
    mocks.refreshSupabaseSession.mockRejectedValue(
      new Error('refresh expired'),
    );
    mocks.signInWithPassword
      .mockResolvedValueOnce(session)
      .mockResolvedValueOnce({ ...session, access_token: 'fresh-login-token' });
    mount();
    await screen.findByText('signedOut');
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));
    await screen.findByText('cambio pendiente');
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar clave' }));

    expect(await screen.findByText('normal')).toBeInTheDocument();
    expect(mocks.signInWithPassword).toHaveBeenNthCalledWith(
      2,
      client,
      'ana@example.test',
      'nueva-clave',
    );
    expect(getAccessToken()).toBe('fresh-login-token');
  });

  it('usa el token renovado notificado por Supabase para solicitudes posteriores', async () => {
    mocks.getCurrentSession.mockResolvedValue(session);
    mocks.authSession.mockResolvedValue({
      email: 'ana@example.test',
      role: 'student',
      studentId: 7,
      mustChangePassword: false,
    });
    mount();

    await screen.findByText('student');
    act(() => {
      authChangeCallback?.('TOKEN_REFRESHED', {
        ...session,
        access_token: 'auto-refreshed-access-test',
      } as BrowserSession);
    });
    expect(getAccessToken()).toBe('auto-refreshed-access-test');
  });

  it('mantiene el bloqueo inicial si el servidor rechaza el cambio', async () => {
    mocks.authSession.mockResolvedValue({
      email: 'ana@example.test',
      role: 'student',
      studentId: 7,
      mustChangePassword: true,
    });
    mocks.changeInitialPassword.mockRejectedValue(
      new Error('cambio rechazado'),
    );
    mount();
    await screen.findByText('signedOut');
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));
    await screen.findByText('cambio pendiente');
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar clave' }));

    await waitFor(() => expect(mocks.changeInitialPassword).toHaveBeenCalled());
    expect(screen.getByText('cambio pendiente')).toBeInTheDocument();
    expect(mocks.refreshSupabaseSession).not.toHaveBeenCalled();
  });

  it('restaura mediante el SDK una sesión de la pestaña y la valida en FastAPI', async () => {
    mocks.getCurrentSession.mockResolvedValue(session);
    mocks.authSession.mockResolvedValue({
      email: 'ana@example.test',
      role: 'student',
      studentId: 7,
      mustChangePassword: false,
    });
    mount();

    expect(await screen.findByText('student')).toBeInTheDocument();
    expect(getAccessToken()).toBe('access-test');
    expect(mocks.signInWithPassword).not.toHaveBeenCalled();
    expect(mocks.authSession).toHaveBeenCalledOnce();
  });
});
