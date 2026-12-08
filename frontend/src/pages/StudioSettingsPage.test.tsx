import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { policyApi } from '../api/policy';
import { StudioSettingsPage } from './StudioSettingsPage';

vi.mock('../api/policy', () => ({
  policyApi: { recoveryPolicy: vi.fn(), updateRecoveryPolicy: vi.fn() },
}));

describe('ajustes del centro', () => {
  beforeEach(() => {
    vi.mocked(policyApi.recoveryPolicy).mockReset();
    vi.mocked(policyApi.updateRecoveryPolicy).mockReset();
  });

  it('carga y guarda la política con motivo y mensaje claro', async () => {
    vi.mocked(policyApi.recoveryPolicy).mockResolvedValue({
      noticeHours: 24,
      recoveryDays: 7,
      updatedAt: '2026-11-17T12:00:00+01:00',
    });
    vi.mocked(policyApi.updateRecoveryPolicy).mockResolvedValue({
      noticeHours: 12,
      recoveryDays: 10,
      updatedAt: '2026-11-18T12:00:00+01:00',
    });
    const user = userEvent.setup();
    render(<StudioSettingsPage />);

    expect(await screen.findByDisplayValue('24')).toBeInTheDocument();
    await user.clear(
      screen.getByRole('spinbutton', { name: 'Preaviso mínimo (horas)' }),
    );
    await user.type(
      screen.getByRole('spinbutton', { name: 'Preaviso mínimo (horas)' }),
      '12',
    );
    await user.clear(
      screen.getByRole('spinbutton', {
        name: 'Plazo de recuperación (días naturales)',
      }),
    );
    await user.type(
      screen.getByRole('spinbutton', {
        name: 'Plazo de recuperación (días naturales)',
      }),
      '10',
    );
    await user.type(
      screen.getByRole('textbox', { name: 'Motivo del cambio' }),
      'Ajuste de política',
    );
    await user.click(screen.getByRole('button', { name: 'Guardar ajustes' }));

    expect(policyApi.updateRecoveryPolicy).toHaveBeenCalledWith({
      noticeHours: 12,
      recoveryDays: 10,
      reason: 'Ajuste de política',
    });
    expect(await screen.findByRole('status')).toHaveTextContent(
      'La política se guardó. Solo afectará las ausencias nuevas.',
    );
  });

  it('permite reintentar si no se puede cargar y muestra fallos al guardar', async () => {
    vi.mocked(policyApi.recoveryPolicy)
      .mockRejectedValueOnce(new Error('Servicio no disponible.'))
      .mockResolvedValueOnce({
        noticeHours: 24,
        recoveryDays: 7,
        updatedAt: '2026-11-17T12:00:00+01:00',
      });
    vi.mocked(policyApi.updateRecoveryPolicy).mockRejectedValue(
      new Error('No se guardó el cambio.'),
    );
    const user = userEvent.setup();
    render(<StudioSettingsPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Servicio no disponible.',
    );
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    await screen.findByDisplayValue('24');
    await user.type(
      screen.getByRole('textbox', { name: 'Motivo del cambio' }),
      'Prueba',
    );
    await user.click(screen.getByRole('button', { name: 'Guardar ajustes' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se guardó el cambio.',
    );
  });
});
