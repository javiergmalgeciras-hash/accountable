import { afterEach, describe, expect, it, vi } from 'vitest';
import { setAccessToken } from '../auth/session';
import { api } from './client';

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('cliente de la API', () => {
  afterEach(() => {
    setAccessToken(null);
    vi.unstubAllGlobals();
  });

  it('construye rutas, parámetros y cuerpos para las operaciones del centro', async () => {
    const fetchMock = vi.fn().mockImplementation(async () => jsonResponse([]));
    vi.stubGlobal('fetch', fetchMock);

    await api.students();
    await api.students('Ana María & Berta');
    await api.createStudent({
      name: 'Ana',
      phone: '+34612345678',
      groupIds: [3],
    });
    await api.updateStudent(4, {
      name: 'Ana',
      phone: '600',
      groupIds: [],
      reason: 'Actualización',
    });
    await api.deactivateStudent(4, { reason: 'Baja solicitada' });
    await api.groups();
    await api.groups('inicial');
    await api.adminSearch('Ana & Reformer');
    await api.recoveryPolicy();
    await api.updateRecoveryPolicy({
      noticeHours: 12,
      recoveryDays: 10,
      reason: 'Cambio',
    });
    await api.signOut();
    await api.createGroup({
      name: 'Matinal',
      level: 'Inicial',
      modality: 'Reformer',
      weeklySchedule: [],
      recurrence: 'Semanal',
      capacity: 8,
      studentIds: [],
    });
    await api.updateGroup(5, {
      name: 'Matinal',
      level: 'Inicial',
      modality: 'Reformer',
      weeklySchedule: [],
      recurrence: 'Semanal',
      capacity: 8,
      studentIds: [],
      reason: 'Horario actualizado',
    });
    await api.sessions('2026-11-18');
    await api.sessions('2026-11-18', '2026-11-24', 5);
    await api.session(9);
    await api.absences();
    await api.registerAbsence(4, 9);
    await api.recoveryOptions(12);
    await api.bookRecovery(12, 14);
    await api.calendar('2026-11-18', '2026-12-29');
    await api.setCalendarDay('2026-11-18', true, 'Festivo');
    await api.enableManualSession(5, '2026-11-18T09:00:00');

    const calls = fetchMock.mock.calls;
    expect(calls.map(([path]) => path)).toEqual([
      '/api/students',
      '/api/students?q=Ana%20Mar%C3%ADa%20%26%20Berta',
      '/api/students',
      '/api/students/4',
      '/api/students/4',
      '/api/groups',
      '/api/groups?q=inicial',
      '/api/admin/search?q=Ana%20%26%20Reformer',
      '/api/recovery-policy',
      '/api/recovery-policy',
      '/api/auth/sign-out',
      '/api/groups',
      '/api/groups/5',
      '/api/sessions?start=2026-11-18&end=2026-11-18',
      '/api/sessions?start=2026-11-18&end=2026-11-24&group_id=5',
      '/api/sessions/9',
      '/api/absences',
      '/api/absences',
      '/api/absences/12/recoveries',
      '/api/recoveries',
      '/api/calendar?start=2026-11-18&end=2026-12-29',
      '/api/calendar/days/2026-11-18',
      '/api/calendar/manual-sessions',
    ]);
    expect(fetchMock.mock.calls[2]?.[1]).toMatchObject({
      method: 'POST',
      body: JSON.stringify({
        name: 'Ana',
        phone: '+34612345678',
        groupIds: [3],
      }),
    });
    expect(fetchMock.mock.calls[3]?.[1]).toMatchObject({
      method: 'PUT',
      body: JSON.stringify({
        name: 'Ana',
        phone: '600',
        groupIds: [],
        reason: 'Actualización',
      }),
    });
    expect(fetchMock.mock.calls[9]?.[1]).toMatchObject({
      method: 'PUT',
      body: JSON.stringify({
        noticeHours: 12,
        recoveryDays: 10,
        reason: 'Cambio',
      }),
    });
    expect(fetchMock.mock.calls[10]?.[1]).toMatchObject({ method: 'POST' });
    expect(fetchMock.mock.calls[4]?.[1]).toMatchObject({ method: 'DELETE' });
    expect(fetchMock.mock.calls[17]?.[1]).toMatchObject({
      method: 'POST',
      body: JSON.stringify({ studentId: 4, sessionId: 9 }),
    });
    expect(fetchMock.mock.calls[21]?.[1]).toMatchObject({
      method: 'PUT',
      body: JSON.stringify({ isNonWorking: true, note: 'Festivo' }),
    });
    expect(fetchMock.mock.calls[22]?.[1]).toMatchObject({
      method: 'POST',
      body: JSON.stringify({ groupId: 5, startsAt: '2026-11-18T09:00:00' }),
    });
  });

  it('incluye la cabecera JSON en una solicitud sin opciones', async () => {
    const fetchMock = vi.fn().mockImplementation(async () => jsonResponse([]));
    vi.stubGlobal('fetch', fetchMock);

    await api.students();

    expect(fetchMock).toHaveBeenCalledWith('/api/students', {
      headers: { 'Content-Type': 'application/json' },
    });
  });

  it('envía el access token actual solo en el encabezado Authorization', async () => {
    const fetchMock = vi.fn().mockImplementation(async () => jsonResponse([]));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('synthetic-access-token');

    await api.students();

    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({
      headers: {
        'Content-Type': 'application/json',
        Authorization: 'Bearer synthetic-access-token',
      },
    });
  });

  it('propaga el detalle devuelto por la API y usa un mensaje genérico si no hay JSON', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ detail: 'Nombre duplicado' }, 409))
      .mockResolvedValueOnce(new Response('', { status: 500 }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(api.students()).rejects.toThrow('Nombre duplicado');
    await expect(api.groups()).rejects.toThrow(
      'No se pudo completar la operación.',
    );
  });

  it('acepta respuestas 204 sin intentar leer JSON', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(
      api.deactivateStudent(9, { reason: 'Baja solicitada' }),
    ).resolves.toBeUndefined();
  });
});
