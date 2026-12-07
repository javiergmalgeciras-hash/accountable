import { beforeEach, describe, expect, it, vi } from 'vitest';
import { setAccessToken } from '../auth/session';
import { downloadExport } from './exports';

describe('descargas de exportación', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    setAccessToken(null);
  });

  it('descarga JSON y conserva el nombre fechado del servidor', async () => {
    const blob = new Blob(['{}'], { type: 'application/json' });
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(blob, {
          status: 200,
          headers: {
            'Content-Disposition':
              'attachment; filename="belen-pilates-backup-v1-20261207T101112Z.json"',
          },
        }),
      ),
    );

    const result = await downloadExport('json');

    expect(fetch).toHaveBeenCalledWith('/api/exports/json', {
      headers: { Accept: 'application/json' },
    });
    expect(result.filename).toBe(
      'belen-pilates-backup-v1-20261207T101112Z.json',
    );
    expect(result.blob).toBeDefined();
  });

  it('muestra errores del servidor y nombres de archivo ausentes', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ detail: 'No autorizado' }), {
            status: 403,
            headers: { 'Content-Type': 'application/json' },
          }),
        )
        .mockResolvedValueOnce(new Response('xlsx', { status: 200 })),
    );

    await expect(downloadExport('xlsx')).rejects.toThrow('No autorizado');
    await expect(downloadExport('xlsx')).rejects.toThrow(
      'El servidor no indicó el nombre del archivo.',
    );
  });

  it('manda el access token en la descarga protegida', async () => {
    setAccessToken('synthetic-admin-token');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response('{}', {
          status: 200,
          headers: {
            'Content-Disposition': 'attachment; filename="backup.json"',
          },
        }),
      ),
    );

    await downloadExport('json');

    expect(fetch).toHaveBeenCalledWith('/api/exports/json', {
      headers: {
        Accept: 'application/json',
        Authorization: 'Bearer synthetic-admin-token',
      },
    });
  });
});
