import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { StudentsPage } from './StudentsPage';
import type { Group, Student } from '../types';

const apiMock = vi.hoisted(() => ({
  students: vi.fn(),
  groups: vi.fn(),
  createStudent: vi.fn(),
  updateStudent: vi.fn(),
  deactivateStudent: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: apiMock }));

const student: Student = {
  id: 8,
  name: 'Ana García',
  phone: '600 123 456',
  active: true,
  groupIds: [3],
};

const group: Group = {
  id: 3,
  name: 'Grupo de mañana',
  level: 'Inicial',
  modality: 'Reformer',
  weekday: 0,
  startTime: '09:00',
  weeklySchedule: [{ weekday: 0, startTime: '09:00', durationMinutes: 60 }],
  recurrence: 'Semanal',
  capacity: 8,
  studentIds: [8],
  active: true,
};

function submitForm() {
  const form = screen
    .getByRole('button', { name: /Crear alumno|Guardar cambios/ })
    .closest('form');
  if (!form) throw new Error('No se encontró el formulario de alumno.');
  fireEvent.submit(form);
}

describe('gestión de alumnos', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.students.mockResolvedValue([student]);
    apiMock.groups.mockResolvedValue([group]);
    apiMock.createStudent.mockResolvedValue(student);
    apiMock.updateStudent.mockResolvedValue(student);
    apiMock.deactivateStudent.mockResolvedValue(undefined);
  });

  it('carga alumnos y grupos y presenta los datos y las asignaciones', async () => {
    render(<StudentsPage search="" />);

    expect(await screen.findByText('Ana García')).toBeInTheDocument();
    expect(screen.getAllByText('Grupo de mañana')).toHaveLength(2);
    expect(
      screen.getByRole('group', { name: 'Grupos asignados' }),
    ).toBeInTheDocument();
    expect(apiMock.students).toHaveBeenCalledWith('');
    expect(apiMock.groups).toHaveBeenCalled();
  });

  it('crea un alumno con nombre normalizado y teléfono opcional vacío', async () => {
    const user = userEvent.setup();
    render(<StudentsPage search="" />);

    await screen.findByText('Ana García');
    await user.type(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
      '  Beatriz   Sol ',
    );
    await user.type(screen.getByLabelText(/Teléfono/), '   ');
    submitForm();

    await waitFor(() =>
      expect(apiMock.createStudent).toHaveBeenCalledWith({
        name: 'Beatriz Sol',
        phone: null,
        groupIds: [],
      }),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se creó el alumno.',
    );
  });

  it('valida nombres vacíos y duplicados normalizados antes de llamar a la API', async () => {
    const user = userEvent.setup();
    render(<StudentsPage search="" />);

    await screen.findByText('Ana García');
    await user.type(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
      ' ana   garcía ',
    );
    submitForm();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Ya existe un alumno con ese nombre.',
    );
    expect(apiMock.createStudent).not.toHaveBeenCalled();

    await user.clear(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
    );
    submitForm();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'El nombre del alumno es obligatorio.',
    );
  });

  it('edita datos y asignaciones sin cambiar el identificador del alumno', async () => {
    const user = userEvent.setup();
    render(<StudentsPage search="" />);

    await user.click(await screen.findByRole('button', { name: 'Editar' }));
    expect(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
    ).toHaveValue('Ana García');
    await user.clear(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
    );
    await user.type(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
      'Ana G.',
    );
    await user.click(screen.getByLabelText(/Grupo de mañana/));
    submitForm();

    await waitFor(() =>
      expect(apiMock.updateStudent).toHaveBeenCalledWith(8, {
        name: 'Ana G.',
        phone: '600 123 456',
        groupIds: [],
      }),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se guardaron los cambios del alumno.',
    );
  });

  it('muestra errores al guardar y permite cancelar la edición', async () => {
    const user = userEvent.setup();
    apiMock.updateStudent.mockRejectedValueOnce(
      new Error('No se pudo guardar.'),
    );
    render(<StudentsPage search="" />);

    await user.click(await screen.findByRole('button', { name: 'Editar' }));
    await user.clear(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
    );
    await user.type(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
      'Ana nueva',
    );
    submitForm();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudo guardar.',
    );

    await user.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(
      screen.getByRole('heading', { name: 'Nuevo alumno' }),
    ).toBeInTheDocument();
  });

  it('confirma la baja y mantiene los registros si la administradora cancela', async () => {
    const user = userEvent.setup();
    const confirm = vi.spyOn(window, 'confirm');
    render(<StudentsPage search="" />);

    await screen.findByText('Ana García');
    confirm.mockReturnValueOnce(false);
    await user.click(screen.getByRole('button', { name: 'Dar de baja' }));
    expect(apiMock.deactivateStudent).not.toHaveBeenCalled();

    confirm.mockReturnValueOnce(true);
    apiMock.students.mockResolvedValueOnce([]);
    await user.click(screen.getByRole('button', { name: 'Dar de baja' }));
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se dio de baja a Ana García.',
    );
    expect(apiMock.deactivateStudent).toHaveBeenCalledWith(8);
    expect(await screen.findByText('Aún no hay alumnos')).toBeInTheDocument();
  });

  it('expone errores de carga y muestra la lista vacía cuando no hay alumnos', async () => {
    apiMock.students.mockRejectedValueOnce(new Error('API no disponible'));
    const firstRender = render(<StudentsPage search="Marta" />);

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'API no disponible',
    );
    expect(apiMock.students).toHaveBeenCalledWith('Marta');

    firstRender.unmount();
    apiMock.students.mockResolvedValueOnce([]);
    const { unmount } = render(<StudentsPage search="Sin resultados" />);
    expect(await screen.findByText('No hay coincidencias')).toBeInTheDocument();
    unmount();
  });
});
