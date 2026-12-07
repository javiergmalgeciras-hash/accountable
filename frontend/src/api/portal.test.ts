import { afterEach, describe, expect, it, vi } from 'vitest';
import { setAccessToken } from '../auth/session';
import { portalApi } from './portal';

describe('cliente del portal', () => {
  afterEach(() => {
    setAccessToken(null);
    vi.unstubAllGlobals();
  });

  it('envía autorización y cuerpos propios del alumno', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ student: { id: 2, name: 'Ana' } }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 3 }), { status: 201 }),
      )
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 4 }), { status: 201 }),
      );
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('synthetic-student-token');

    await portalApi.get();
    await portalApi.reportAbsence(11);
    await portalApi.recoveryOptions(3);
    await portalApi.bookRecovery(3, 12);

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      '/api/portal',
      '/api/portal/absences',
      '/api/portal/absences/3/recoveries',
      '/api/portal/recoveries',
    ]);
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({
      headers: { Authorization: 'Bearer synthetic-student-token' },
    });
    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({
      method: 'POST',
      body: JSON.stringify({ sessionId: 11 }),
    });
    expect(fetchMock.mock.calls[3]?.[1]).toMatchObject({
      body: JSON.stringify({ absenceId: 3, sessionId: 12 }),
    });
  });

  it('propaga errores de autorización del servidor', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: 'Acceso denegado.' }), {
          status: 403,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    await expect(portalApi.get()).rejects.toThrow('Acceso denegado.');
  });
});
