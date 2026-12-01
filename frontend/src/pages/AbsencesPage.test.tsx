import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AbsencesPage } from './AbsencesPage';
import type { AbsenceRecord, RecoveryOption } from '../types';

const apiMock = vi.hoisted(() => ({
  absences: vi.fn(),
  recoveryOptions: vi.fn(),
  bookRecovery: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: apiMock }));

const absence: AbsenceRecord = {
  id: 1,
  studentId: 7,
  studentName: 'Alumna de prueba',
  sessionId: 12,
  sessionStartsAt: '2026-11-17T08:00:00',
  sessionDurationMinutes: 60,
  groupName: 'Reformer mañana',
  level: 'Inicial',
  modality: 'Reformer',
  registeredAt: '2026-11-15T08:00:00',
  recoveryCount: 0,
  deadline: '2026-11-24',
};

const recovery: RecoveryOption = {
  id: 21,
  startsAt: '2026-11-20T09:00:00',
  durationMinutes: 60,
  capacity: 8,
  occupancy: 6,
  freeSeats: 2,
  deadline: '2026-11-24',
  group: {
    id: 5,
    name: 'Grupo compatible',
    level: 'Inicial',
    modality: 'Reformer',
  },
};

describe('búsqueda de recuperaciones', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.absences.mockResolvedValue([absence]);
    apiMock.recoveryOptions.mockResolvedValue([]);
  });

  it('muestra el plazo aunque no haya sesiones compatibles', async () => {
    render(<AbsencesPage />);

    fireEvent.click(
      await screen.findByRole('button', { name: 'Buscar recuperación' }),
    );

    expect(
      await screen.findByText(/hasta el 24 de noviembre incluido/),
    ).toBeInTheDocument();
    expect(
      screen.getByText('No hay sesiones con plaza dentro del plazo.'),
    ).toBeInTheDocument();
  });

  it('muestra el resumen y confirma una recuperación compatible', async () => {
    const user = userEvent.setup();
    apiMock.recoveryOptions.mockResolvedValue([recovery]);
    render(<AbsencesPage />);

    await user.click(
      await screen.findByRole('button', { name: 'Buscar recuperación' }),
    );
    await user.click(
      await screen.findByRole('button', { name: 'Elegir sesión' }),
    );
    expect(screen.getByRole('dialog')).toHaveTextContent(
      'Confirmar recuperación',
    );
    expect(screen.getByRole('dialog')).toHaveTextContent('Grupo compatible');

    await user.click(screen.getByRole('button', { name: 'Confirmar reserva' }));

    await waitFor(() =>
      expect(apiMock.bookRecovery).toHaveBeenCalledWith(1, 21),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Recuperación confirmada para Alumna de prueba.',
    );
    expect(
      screen.queryByRole('button', { name: 'Cancelar recuperación' }),
    ).not.toBeInTheDocument();
  });

  it('presenta errores al buscar opciones o reservar una recuperación', async () => {
    const user = userEvent.setup();
    apiMock.recoveryOptions.mockRejectedValueOnce(new Error('No hay conexión'));
    render(<AbsencesPage />);

    await user.click(
      await screen.findByRole('button', { name: 'Buscar recuperación' }),
    );
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No hay conexión',
    );

    apiMock.recoveryOptions.mockResolvedValueOnce([recovery]);
    await user.click(
      screen.getByRole('button', { name: 'Buscar recuperación' }),
    );
    await user.click(
      await screen.findByRole('button', { name: 'Elegir sesión' }),
    );
    apiMock.bookRecovery.mockRejectedValueOnce(new Error('La clase se llenó'));
    await user.click(screen.getByRole('button', { name: 'Confirmar reserva' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'La clase se llenó',
    );
  });
});
