import { fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { portalApi, type StudentPortalData } from '../api/portal';
import { StudentPortalPage } from './StudentPortalPage';

vi.mock('../api/portal', () => ({
  portalApi: {
    get: vi.fn(),
    reportAbsence: vi.fn(),
    recoveryOptions: vi.fn(),
    bookRecovery: vi.fn(),
  },
}));

const classSession = {
  id: 11,
  startsAt: '2030-05-10T09:00:00+02:00',
  durationMinutes: 50,
  classType: 'group' as const,
  capacity: 6,
  reservedPlaces: 4,
  freeSeats: 2,
  absenceId: null,
  recoveryId: null,
  group: {
    id: 3,
    name: 'Pilates de mañana',
    level: 'Inicial',
    modality: 'Reformer',
  },
};

const portal: StudentPortalData = {
  student: { id: 2, name: 'Ana' },
  period: { start: '2030-04-10', end: '2030-06-21' },
  sessions: [classSession],
  absences: [],
  recoveries: [],
};

describe('portal del alumno', () => {
  beforeEach(() => {
    vi.mocked(portalApi.get).mockReset();
    vi.mocked(portalApi.reportAbsence).mockReset().mockResolvedValue({});
    vi.mocked(portalApi.recoveryOptions).mockReset();
    vi.mocked(portalApi.bookRecovery).mockReset().mockResolvedValue({});
  });

  it('muestra las clases propias y permite avisar una ausencia', async () => {
    const updated: StudentPortalData = {
      ...portal,
      sessions: [{ ...classSession, absenceId: 31 }],
      absences: [
        {
          id: 31,
          sessionId: 11,
          registeredAt: classSession.startsAt,
          sessionStartsAt: classSession.startsAt,
          groupName: 'Pilates de mañana',
          deadline: '2030-05-17',
        },
      ],
    };
    vi.mocked(portalApi.get)
      .mockResolvedValueOnce(portal)
      .mockResolvedValueOnce(updated);
    const user = userEvent.setup();
    render(<StudentPortalPage />);

    expect(await screen.findByText('Hola, Ana')).toBeInTheDocument();
    expect(screen.getByText('Pilates de mañana')).toBeInTheDocument();
    expect(screen.getByText('2 plazas disponibles de 6')).toBeInTheDocument();
    expect(screen.queryByText(/600\d{6}/)).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Avisar ausencia' }));

    expect(portalApi.reportAbsence).toHaveBeenCalledWith(11);
    expect(await screen.findByText('Ausencia registrada')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent(
      'La ausencia quedó registrada.',
    );
  });

  it('permite reservar una clase elegible y no ofrece cancelar la reserva', async () => {
    const withAbsence: StudentPortalData = {
      ...portal,
      sessions: [{ ...classSession, absenceId: 31 }],
      absences: [
        {
          id: 31,
          sessionId: 11,
          registeredAt: classSession.startsAt,
          sessionStartsAt: classSession.startsAt,
          groupName: 'Pilates de mañana',
          deadline: '2030-05-17',
        },
      ],
    };
    const booked: StudentPortalData = {
      ...withAbsence,
      sessions: [
        { ...classSession, absenceId: 31 },
        {
          ...classSession,
          id: 12,
          startsAt: '2030-05-12T10:00:00+02:00',
          recoveryId: 44,
          group: {
            id: 4,
            name: 'Pilates de tarde',
            level: 'Intermedio',
            modality: 'Mat',
          },
        },
      ],
      recoveries: [
        {
          id: 44,
          absenceId: 31,
          sessionId: 12,
          confirmedAt: '2030-05-12T10:00:00+02:00',
          status: 'confirmed',
        },
      ],
    };
    vi.mocked(portalApi.get)
      .mockResolvedValueOnce(withAbsence)
      .mockResolvedValueOnce(booked);
    vi.mocked(portalApi.recoveryOptions).mockResolvedValue([
      {
        id: 12,
        startsAt: '2030-05-12T10:00:00+02:00',
        durationMinutes: 50,
        freeSeats: 1,
        group: {
          name: 'Pilates de tarde',
          level: 'Intermedio',
          modality: 'Mat',
        },
      },
    ]);
    const user = userEvent.setup();
    render(<StudentPortalPage />);

    await user.click(
      await screen.findByRole('button', { name: 'Buscar recuperación' }),
    );
    expect(await screen.findByText(/Pilates de tarde/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Elegir sesión' }));

    const dialog = screen.getByRole('dialog', {
      name: 'Confirmar recuperación',
    });
    expect(dialog).toHaveTextContent('Pilates de mañana');
    expect(dialog).toHaveTextContent('Pilates de tarde');
    expect(dialog).toHaveTextContent('17 de mayo de 2030');
    expect(portalApi.bookRecovery).not.toHaveBeenCalled();
    await user.click(
      within(dialog).getByRole('button', { name: 'Confirmar reserva' }),
    );

    expect(portalApi.bookRecovery).toHaveBeenCalledWith(31, 12);
    expect(
      await screen.findByText('Recuperación reservada'),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /cancelar/i }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent(
      'La clase de recuperación quedó reservada.',
    );
  });

  it('muestra errores de carga y permite volver a intentar', async () => {
    vi.mocked(portalApi.get)
      .mockRejectedValueOnce(new Error('Sesión caducada.'))
      .mockResolvedValueOnce(portal);
    render(<StudentPortalPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Sesión caducada.',
    );

    fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByText('Hola, Ana')).toBeInTheDocument();
  });
});
