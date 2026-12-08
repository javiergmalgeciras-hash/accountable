import { beforeEach, describe, expect, it, vi } from 'vitest';
import { request } from './client';
import { accountsApi } from './accounts';

vi.mock('./client', () => ({ request: vi.fn() }));

describe('accountsApi', () => {
  beforeEach(() => {
    vi.mocked(request).mockReset().mockResolvedValue({});
  });

  it('crea el acceso del alumno existente con el contrato de Auth Admin', async () => {
    const body = {
      email: 'ana@example.test',
      initialPassword: 'clave-de-prueba',
    };

    await accountsApi.createStudentAccount(8, body);

    expect(request).toHaveBeenCalledWith('/students/8/account', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  });
});
