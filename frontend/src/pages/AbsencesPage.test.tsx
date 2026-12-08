import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AbsencesPage } from './AbsencesPage';
import type { AbsenceRecord, RecoveryOption } from '../types';

const apiMock = vi.hoisted(() => ({
  students: vi.fn(),
  studentSessions: vi.fn(),
}));

const bookingsMock = vi.hoisted(() => ({
  absences: vi.fn(),
  registerAbsence: vi.fn(),
  recoveryOptions: vi.fn(),
  bookRecovery: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: apiMock }));
vi.mock('../api/bookings', () => ({ bookingsApi: bookingsMock }));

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
  classType: 'group',
  deadline: '2026-11-24',
  group: {
    id: 5,
    name: 'Grupo compatible',
    level: 'Inicial',
    modality: 'Reformer',
  },
};

const student = {
  id: 7,
  name: 'Alumna de prueba',
  phone: '+34600000007',
  active: true,
  groupIds: [5],
};

const studentSession = {
  id: 12,
  startsAt: '2026-11-24T08:00:00',
  durationMinutes: 60,
  capacity: 8,
  occupancy: 6,
  freeSeats: 2,
  status: 'Disponible',
  classType: 'group' as const,
  enabled: true,
  manual: false,
  group: {
    id: 5,
    name: 'Reformer mañana',
    level: 'Inicial',
    modality: 'Reformer',
    classType: 'group' as const,
  },
  students: [],
  absences: [],
  recoveries: [],
  labels: [],
};

describe('búsqueda de recuperaciones', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    bookingsMock.absences.mockResolvedValue([absence]);
    apiMock.students.mockResolvedValue([student]);
    apiMock.studentSessions.mockResolvedValue([studentSession]);
    bookingsMock.registerAbsence.mockResolvedValue({});
    bookingsMock.recoveryOptions.mockResolvedValue([]);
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
    bookingsMock.recoveryOptions.mockResolvedValue([recovery]);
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
      expect(bookingsMock.bookRecovery).toHaveBeenCalledWith(1, 21),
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
    bookingsMock.recoveryOptions.mockRejectedValueOnce(
      new Error('No hay conexión'),
    );
    render(<AbsencesPage />);

    await user.click(
      await screen.findByRole('button', { name: 'Buscar recuperación' }),
    );
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No hay conexión',
    );

    bookingsMock.recoveryOptions.mockResolvedValueOnce([recovery]);
    await user.click(
      screen.getByRole('button', { name: 'Buscar recuperación' }),
    );
    await user.click(
      await screen.findByRole('button', { name: 'Elegir sesión' }),
    );
    bookingsMock.bookRecovery.mockRejectedValueOnce(
      new Error('La clase se llenó'),
    );
    await user.click(screen.getByRole('button', { name: 'Confirmar reserva' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'La clase se llenó',
    );
  });

  it('busca un alumno, carga sus clases y confirma una ausencia rÃ¡pida', async () => {
    const user = userEvent.setup();
    render(<AbsencesPage />);

    await user.type(screen.getByRole('textbox', { name: 'Alumno' }), 'Alumna');
    await user.click(screen.getByRole('button', { name: 'Buscar alumno' }));
    await user.click(
      await screen.findByRole('button', { name: /Alumna de prueba/ }),
    );
    expect(apiMock.studentSessions).toHaveBeenCalledWith(student.id);
    expect(
      await screen.findByRole('heading', {
        name: 'Clases de Alumna de prueba',
      }),
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole('button', { name: 'Registrar ausencia' }),
    );
    await user.click(
      screen.getByRole('button', { name: 'Confirmar ausencia' }),
    );

    await waitFor(() =>
      expect(bookingsMock.registerAbsence).toHaveBeenCalledWith(
        student.id,
        studentSession.id,
      ),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Ausencia registrada para Alumna de prueba.',
    );
  });
});
