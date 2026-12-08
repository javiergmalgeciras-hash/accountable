import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { adminApi } from '../api/admin';
import { api } from '../api/client';
import { dateKey, shiftDate } from '../domain/dates';
import type { Group, PilatesSession, Student } from '../types';
import { AdminCorrectionsPage } from './AdminCorrectionsPage';

const { adminMock, apiMock } = vi.hoisted(() => ({
  adminMock: {
    correctionRecords: vi.fn(),
    correctStudentProfile: vi.fn(),
    correctGroup: vi.fn(),
    revokeAbsence: vi.fn(),
    moveRecovery: vi.fn(),
  },
  apiMock: {
    students: vi.fn(),
    groups: vi.fn(),
    sessions: vi.fn(),
  },
}));

vi.mock('../api/admin', () => ({ adminApi: adminMock }));
vi.mock('../api/client', () => ({ api: apiMock }));

const originDate = dateKey(shiftDate(new Date(), -1));
const futureDate = dateKey(shiftDate(new Date(), 2));
const deadline = dateKey(shiftDate(new Date(), 7));

const student: Student = {
  id: 21,
  name: 'Alumna de prueba',
  phone: '+34612345678',
  active: true,
  groupIds: [31],
  hasAccount: false,
};

const group: Group = {
  id: 31,
  name: 'Reformer inicial',
  level: 'Inicial',
  modality: 'Reformer',
  weekday: 2,
  startTime: '09:00',
  weeklySchedule: [{ weekday: 2, startTime: '09:00', durationMinutes: 60 }],
  recurrence: 'Semanal',
  endDate: null,
  oneOffDate: null,
  classType: 'group',
  capacity: 8,
  studentIds: [21],
  active: true,
};

const destination: PilatesSession = {
  id: 41,
  startsAt: `${futureDate}T10:00:00`,
  durationMinutes: 60,
  capacity: 8,
  occupancy: 5,
  freeSeats: 3,
  status: 'Disponible',
  classType: 'group',
  enabled: true,
  manual: false,
  group: {
    id: 32,
    name: 'Reformer tarde',
    level: 'Intermedio',
    modality: 'Reformer',
    recurrence: 'Semanal',
    classType: 'group',
  },
  students: [],
  absences: [],
  recoveries: [],
  labels: [],
};

function prepareApi() {
  apiMock.students.mockResolvedValue([student]);
  apiMock.groups.mockResolvedValue([group]);
  apiMock.sessions.mockResolvedValue([destination]);
  adminMock.correctionRecords.mockResolvedValue({
    absences: [
      {
        id: 51,
        studentId: student.id,
        studentName: student.name,
        sessionId: 42,
        sessionStartsAt: `${originDate}T09:00:00`,
        durationMinutes: 60,
        classType: 'group',
        groupName: group.name,
        entitlementStatus: 'available',
        deadline,
      },
    ],
    recoveries: [
      {
        id: 61,
        absenceId: 52,
        studentId: student.id,
        studentName: student.name,
        sessionId: 43,
        sessionStartsAt: `${originDate}T11:00:00`,
        durationMinutes: 60,
        classType: 'group',
        groupName: group.name,
        originStartsAt: `${originDate}T09:00:00`,
        originDurationMinutes: 60,
        originClassType: 'group',
        deadline,
      },
    ],
  });
  adminMock.correctStudentProfile.mockResolvedValue(student);
  adminMock.correctGroup.mockResolvedValue(group);
  adminMock.revokeAbsence.mockResolvedValue({});
  adminMock.moveRecovery.mockResolvedValue({});
}

describe('correcciones administrativas', () => {
  beforeEach(() => {
    vi.mocked(adminApi.correctionRecords).mockReset();
    vi.mocked(adminApi.correctStudentProfile).mockReset();
    vi.mocked(adminApi.correctGroup).mockReset();
    vi.mocked(adminApi.revokeAbsence).mockReset();
    vi.mocked(adminApi.moveRecovery).mockReset();
    vi.mocked(api.students).mockReset();
    vi.mocked(api.groups).mockReset();
    vi.mocked(api.sessions).mockReset();
    prepareApi();
  });

  it('carga y aplica una corrección de perfil con el motivo indicado', async () => {
    const user = userEvent.setup();
    render(<AdminCorrectionsPage />);

    const panel = await screen.findByRole('tabpanel', {
      name: 'Perfil del alumno',
    });
    await within(panel).findByLabelText('Nombre');
    await waitFor(() =>
      expect(within(panel).getByLabelText('Nombre')).toHaveValue(student.name),
    );
    await user.clear(within(panel).getByLabelText('Nombre'));
    await user.type(within(panel).getByLabelText('Nombre'), 'Nombre corregido');
    await user.type(
      within(panel).getByLabelText('Motivo de la corrección'),
      'Corrección de contacto',
    );
    await user.click(
      screen.getByRole('button', { name: 'Guardar corrección de perfil' }),
    );

    expect(adminApi.correctStudentProfile).toHaveBeenCalledWith(21, {
      name: 'Nombre corregido',
      phone: student.phone,
      reason: 'Corrección de contacto',
    });
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Datos del alumno corregidos.',
    );
  });

  it('conserva horarios y asignaciones al corregir un grupo', async () => {
    const user = userEvent.setup();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    render(<AdminCorrectionsPage />);
    await screen.findByRole('tabpanel', { name: 'Perfil del alumno' });
    await waitFor(() =>
      expect(
        within(
          screen.getByRole('tabpanel', { name: 'Perfil del alumno' }),
        ).getByLabelText('Nombre'),
      ).toHaveValue(student.name),
    );
    await user.click(screen.getByRole('tab', { name: 'Grupo' }));
    const panel = screen.getByRole('tabpanel', { name: 'Grupo' });
    await user.clear(within(panel).getByLabelText('Nombre'));
    await user.type(within(panel).getByLabelText('Nombre'), 'Grupo corregido');
    await user.type(
      within(panel).getByLabelText('Motivo de la corrección'),
      'Corrección del nombre',
    );
    await user.click(
      screen.getByRole('button', { name: 'Guardar corrección de grupo' }),
    );

    expect(adminApi.correctGroup).toHaveBeenCalledWith(
      31,
      expect.objectContaining({
        name: 'Grupo corregido',
        weeklySchedule: group.weeklySchedule,
        studentIds: group.studentIds,
        reason: 'Corrección del nombre',
      }),
    );
  });

  it('pide motivo y confirmación antes de revocar una ausencia', async () => {
    const user = userEvent.setup();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    render(<AdminCorrectionsPage />);
    await screen.findByRole('tabpanel', { name: 'Perfil del alumno' });
    await user.click(screen.getByRole('tab', { name: 'Ausencia' }));
    const panel = screen.getByRole('tabpanel', { name: 'Ausencia' });
    expect(
      within(panel).getByRole('combobox', { name: 'Ausencia' }),
    ).toHaveDisplayValue(/Alumna de prueba/);
    await user.type(
      within(panel).getByLabelText('Motivo de la corrección'),
      'Registro duplicado',
    );
    await user.click(screen.getByRole('button', { name: 'Revocar ausencia' }));

    expect(window.confirm).toHaveBeenCalledWith(
      '¿Revocar esta ausencia y restaurar la plaza?',
    );
    expect(adminApi.revokeAbsence).toHaveBeenCalledWith(51, {
      reason: 'Registro duplicado',
    });
  });

  it('selecciona la siguiente ausencia elegible después de una revocación', async () => {
    const user = userEvent.setup();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    adminMock.correctionRecords
      .mockResolvedValueOnce({
        absences: [
          {
            id: 51,
            studentId: student.id,
            studentName: student.name,
            sessionId: 42,
            sessionStartsAt: `${originDate}T09:00:00`,
            durationMinutes: 60,
            classType: 'group',
            groupName: group.name,
            entitlementStatus: 'available',
            deadline,
          },
          {
            id: 52,
            studentId: 22,
            studentName: 'Otra alumna',
            sessionId: 44,
            sessionStartsAt: `${originDate}T11:00:00`,
            durationMinutes: 60,
            classType: 'group',
            groupName: 'Suelo inicial',
            entitlementStatus: 'available',
            deadline,
          },
        ],
        recoveries: [],
      })
      .mockResolvedValueOnce({
        absences: [
          {
            id: 52,
            studentId: 22,
            studentName: 'Otra alumna',
            sessionId: 44,
            sessionStartsAt: `${originDate}T11:00:00`,
            durationMinutes: 60,
            classType: 'group',
            groupName: 'Suelo inicial',
            entitlementStatus: 'available',
            deadline,
          },
        ],
        recoveries: [],
      });
    render(<AdminCorrectionsPage />);

    await screen.findByRole('tabpanel', { name: 'Perfil del alumno' });
    await user.click(screen.getByRole('tab', { name: 'Ausencia' }));
    const panel = screen.getByRole('tabpanel', { name: 'Ausencia' });
    await user.type(
      within(panel).getByLabelText('Motivo de la corrección'),
      'Registro duplicado',
    );
    await user.click(screen.getByRole('button', { name: 'Revocar ausencia' }));

    await waitFor(() =>
      expect(
        within(panel).getByRole('combobox', { name: 'Ausencia' }),
      ).toHaveValue('52'),
    );
    expect(
      within(panel).getByRole('button', { name: 'Revocar ausencia' }),
    ).toBeEnabled();
    expect(
      within(panel).getByRole('combobox', { name: 'Ausencia' }),
    ).toHaveDisplayValue(/Otra alumna/);
  });

  it('solo ofrece destinos con plaza, mismo tipo y dentro del plazo', async () => {
    const user = userEvent.setup();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    render(<AdminCorrectionsPage />);
    await screen.findByRole('tabpanel', { name: 'Perfil del alumno' });
    await user.click(screen.getByRole('tab', { name: 'Recuperación' }));
    const panel = screen.getByRole('tabpanel', { name: 'Recuperación' });
    expect(within(panel).getByLabelText('Nueva clase')).toHaveDisplayValue(
      /Reformer tarde/,
    );
    await user.type(
      within(panel).getByLabelText('Motivo de la corrección'),
      'Cambio de horario',
    );
    await user.click(screen.getByRole('button', { name: 'Mover reserva' }));

    expect(adminApi.moveRecovery).toHaveBeenCalledWith(61, {
      sessionId: 41,
      reason: 'Cambio de horario',
    });
  });

  it('muestra errores de carga y permite volver a intentarlo', async () => {
    const user = userEvent.setup();
    adminMock.correctionRecords
      .mockRejectedValueOnce(new Error('Servicio no disponible.'))
      .mockResolvedValueOnce({ absences: [], recoveries: [] });
    render(<AdminCorrectionsPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Servicio no disponible.',
    );
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByRole('tab', { name: 'Ausencia' })).toBeVisible();
  });
});
