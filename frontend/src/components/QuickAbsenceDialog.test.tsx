import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { QuickAbsenceDialog } from './QuickAbsenceDialog';
import type { PilatesSession, Student } from '../types';

const apiMock = vi.hoisted(() => ({
  students: vi.fn(),
  registerAbsence: vi.fn(),
  request: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: apiMock, request: apiMock.request }));

const student: Student = {
  id: 17,
  name: 'Alumna elegida',
  phone: '+34612345678',
  active: true,
  groupIds: [4],
  hasAccount: false,
};

const eligibleSession: PilatesSession = {
  id: 29,
  startsAt: '2026-11-20T10:00:00+01:00',
  durationMinutes: 50,
  capacity: 8,
  occupancy: 4,
  freeSeats: 4,
  status: 'Disponible',
  classType: 'group',
  enabled: true,
  manual: false,
  group: {
    id: 4,
    name: 'Grupo de jueves',
    level: 'Inicial',
    modality: 'Reformer',
  },
  students: [],
  absences: [],
  recoveries: [],
  labels: [],
};

describe('ausencia rápida', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.students.mockResolvedValue([student]);
    apiMock.registerAbsence.mockResolvedValue({});
    apiMock.request.mockResolvedValue([eligibleSession]);
  });

  it('carga solo las clases elegibles del alumno seleccionado y confirma su ausencia', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const onRegistered = vi.fn();
    render(
      <QuickAbsenceDialog onClose={onClose} onRegistered={onRegistered} />,
    );

    await user.type(screen.getByLabelText('Alumno'), 'Alumna elegida');
    await user.click(screen.getByRole('button', { name: 'Buscar alumno' }));
    await user.click(screen.getByRole('button', { name: /Alumna elegida/ }));

    expect(apiMock.request).toHaveBeenCalledWith(
      '/sessions/quick-absence?student_id=17',
    );
    expect(
      await screen.findByText('Grupo de jueves · Inicial · Reformer'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Confirmar ausencia' }),
    ).toBeDisabled();

    await user.click(screen.getByRole('button', { name: /Grupo de jueves/ }));
    await user.click(
      screen.getByRole('button', { name: 'Confirmar ausencia' }),
    );

    await waitFor(() =>
      expect(apiMock.registerAbsence).toHaveBeenCalledWith(17, 29),
    );
    expect(onRegistered).toHaveBeenCalledWith(student);
    expect(onClose).toHaveBeenCalledOnce();
  });

  it('muestra que no hay clases con preaviso suficiente', async () => {
    apiMock.request.mockResolvedValue([]);
    render(<QuickAbsenceDialog onClose={vi.fn()} onRegistered={vi.fn()} />);

    fireEvent.change(screen.getByLabelText('Alumno'), {
      target: { value: 'Alumna elegida' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Buscar alumno' }));
    await waitFor(() =>
      expect(apiMock.students).toHaveBeenCalledWith('Alumna elegida'),
    );
    fireEvent.click(
      await screen.findByRole('button', { name: /Alumna elegida/ }),
    );

    expect(
      await screen.findByText(
        'No hay clases con preaviso suficiente para este alumno.',
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Confirmar ausencia' }),
    ).toBeDisabled();
  });
});
