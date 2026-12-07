import { getAccessToken } from '../auth/session';

export type ExportFormat = 'json' | 'xlsx';

export type DownloadedExport = {
  blob: Blob;
  filename: string;
};

export async function downloadExport(
  format: ExportFormat,
): Promise<DownloadedExport> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    Accept: format === 'json' ? 'application/json' : '*/*',
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api/exports/${format}`, {
    headers,
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(payload?.detail ?? 'No se pudo generar la copia.');
  }
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const filename = disposition.match(/filename="?([^";]+)"?/i)?.[1];
  if (!filename)
    throw new Error('El servidor no indicó el nombre del archivo.');
  return { blob: await response.blob(), filename };
}
