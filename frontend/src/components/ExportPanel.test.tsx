import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { downloadExport } from '../api/exports';
import { ExportPanel } from './ExportPanel';

vi.mock('../api/exports', () => ({ downloadExport: vi.fn() }));

describe('panel de copias', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal('URL', {
      ...URL,
      createObjectURL: vi.fn(() => 'blob:backup'),
      revokeObjectURL: vi.fn(),
    });
  });

  it('muestra carga y éxito al guardar el archivo recibido', async () => {
    vi.mocked(downloadExport).mockResolvedValue({
      blob: new Blob(['{}']),
      filename: 'backup.json',
    });
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {});
    render(<ExportPanel />);

    fireEvent.click(
      screen.getByRole('button', { name: 'Descargar copia JSON' }),
    );

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Copia descargada: backup.json',
    );
    expect(downloadExport).toHaveBeenCalledWith('json');
    expect(click).toHaveBeenCalledOnce();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:backup');
  });

  it('muestra el error de exportación', async () => {
    vi.mocked(downloadExport).mockRejectedValue(
      new Error('Servicio no disponible'),
    );
    render(<ExportPanel />);

    fireEvent.click(
      screen.getByRole('button', { name: 'Descargar Excel (.xlsx)' }),
    );

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Servicio no disponible',
    );
  });
});
