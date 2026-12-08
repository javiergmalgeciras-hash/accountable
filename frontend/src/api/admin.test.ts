import { beforeEach, describe, expect, it, vi } from 'vitest';
import { request } from './client';
import { adminApi } from './admin';

vi.mock('./client', () => ({ request: vi.fn() }));

describe('adminApi', () => {
  beforeEach(() => {
    vi.mocked(request).mockReset().mockResolvedValue({});
  });

  it('envía las correcciones con método, destino y motivo', async () => {
    await adminApi.correctionRecords();
    await adminApi.correctStudentProfile(7, {
      name: 'Ana Corregida',
      phone: '+34600111222',
      reason: 'Teléfono actualizado',
    });
    await adminApi.correctGroup(9, {
      name: 'Grupo actualizado',
      level: 'Inicial',
      modality: 'Reformer',
      weeklySchedule: [],
      recurrence: 'Semanal',
      capacity: 6,
      studentIds: [],
      reason: 'Aforo revisado',
    });
    await adminApi.revokeAbsence(11, { reason: 'Ausencia duplicada' });
    await adminApi.moveRecovery(13, {
      sessionId: 15,
      reason: 'Cambio solicitado',
    });

    expect(request).toHaveBeenNthCalledWith(1, '/admin/correction-records');
    expect(request).toHaveBeenNthCalledWith(2, '/admin/students/7/profile', {
      method: 'PUT',
      body: JSON.stringify({
        name: 'Ana Corregida',
        phone: '+34600111222',
        reason: 'Teléfono actualizado',
      }),
    });
    expect(request).toHaveBeenNthCalledWith(
      3,
      '/admin/groups/9',
      expect.objectContaining({ method: 'PUT' }),
    );
    expect(request).toHaveBeenNthCalledWith(
      4,
      '/corrections/absences/11/revoke',
      expect.objectContaining({ method: 'POST' }),
    );
    expect(request).toHaveBeenNthCalledWith(
      5,
      '/corrections/recoveries/13/move',
      expect.objectContaining({ method: 'POST' }),
    );
  });
});
