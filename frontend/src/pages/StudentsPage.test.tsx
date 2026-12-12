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

const accountsMock = vi.hoisted(() => ({
  createStudentAccount: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: apiMock }));
vi.mock('../api/accounts', () => ({ accountsApi: accountsMock }));

const student: Student = {
  id: 8,
  name: 'Ana García',
  phone: '+34600123456',
  active: true,
  hasAccount: false,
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
  classType: 'group',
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
    accountsMock.createStudentAccount.mockResolvedValue({
      accountId: 'account-8',
      studentId: student.id,
      email: 'ana@example.test',
    });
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

  it('crea un alumno con nombre normalizado y teléfono obligatorio', async () => {
    const user = userEvent.setup();
    render(<StudentsPage search="" />);

    await screen.findByText('Ana García');
    await user.type(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
      '  Beatriz   Sol ',
    );
    await user.type(screen.getByLabelText('Teléfono'), '612 345 678');
    submitForm();

    await waitFor(() =>
      expect(apiMock.createStudent).toHaveBeenCalledWith({
        name: 'Beatriz Sol',
        phone: '612 345 678',
        groupIds: [],
      }),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se creó el alumno.',
    );
  });

  it('permite nombres repetidos y valida campos obligatorios', async () => {
    const user = userEvent.setup();
    render(<StudentsPage search="" />);

    await screen.findByText('Ana García');
    await user.type(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
      ' ana   garcía ',
    );
    await user.type(screen.getByLabelText('Teléfono'), '612 345 679');
    submitForm();
    await waitFor(() => expect(apiMock.createStudent).toHaveBeenCalled());

    await user.clear(
      screen.getByLabelText('Nombre', { selector: '#student-name' }),
    );
    submitForm();
    expect(await screen.findByRole('alert')).toHaveTextContent('obligatorio');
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
    await user.type(
      screen.getByLabelText('Motivo de los cambios'),
      'Actualización del perfil',
    );
    submitForm();

    await waitFor(() =>
      expect(apiMock.updateStudent).toHaveBeenCalledWith(8, {
        name: 'Ana G.',
        phone: '+34600123456',
        groupIds: [],
        reason: 'Actualización del perfil',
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
    await user.type(
      screen.getByLabelText('Motivo de los cambios'),
      'Corrección de prueba',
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
    const prompt = vi.spyOn(window, 'prompt');
    render(<StudentsPage search="" />);

    await screen.findByText('Ana García');
    confirm.mockReturnValueOnce(false);
    await user.click(screen.getByRole('button', { name: 'Dar de baja' }));
    expect(apiMock.deactivateStudent).not.toHaveBeenCalled();

    confirm.mockReturnValueOnce(true);
    prompt.mockReturnValueOnce('Cambio de escuela');
    apiMock.students.mockResolvedValueOnce([]);
    await user.click(screen.getByRole('button', { name: 'Dar de baja' }));
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se dio de baja a Ana García.',
    );
    expect(apiMock.deactivateStudent).toHaveBeenCalledWith(8, {
      reason: 'Cambio de escuela',
    });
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

  it('muestra el estado de cuenta y ofrece crear acceso solo si falta', async () => {
    const user = userEvent.setup();
    const { unmount } = render(<StudentsPage search="" />);

    expect(await screen.findByText('Sin cuenta de acceso')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Crear acceso' }));
    expect(
      screen.getByRole('dialog', { name: 'Crear acceso para Ana García' }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/La contraseña no se guarda en la ficha del alumno/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/cambiarla al iniciar sesión por primera vez/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Cancelar' }));
    unmount();

    apiMock.students.mockResolvedValueOnce([{ ...student, hasAccount: true }]);
    const secondRender = render(<StudentsPage search="con cuenta" />);
    expect(
      await screen.findByText('Cuenta de acceso creada'),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Crear acceso' }),
    ).not.toBeInTheDocument();
    secondRender.unmount();
  });

  it('crea el acceso, limpia la contraseña al enviar y pide comunicar credenciales en privado', async () => {
    const user = userEvent.setup();
    let finishCreation!: (account: {
      accountId: string;
      studentId: number;
      email: string;
    }) => void;
    accountsMock.createStudentAccount.mockReturnValueOnce(
      new Promise((resolve) => {
        finishCreation = resolve;
      }),
    );
    render(<StudentsPage search="" />);

    await user.click(
      await screen.findByRole('button', { name: 'Crear acceso' }),
    );
    await user.type(
      screen.getByLabelText('Correo electrónico'),
      'ana@example.test',
    );
    await user.type(
      screen.getByLabelText('Contraseña inicial'),
      'Inicio-sintetico-123',
    );
    await user.click(
      screen.getByRole('button', { name: 'Crear cuenta de acceso' }),
    );

    await waitFor(() =>
      expect(accountsMock.createStudentAccount).toHaveBeenCalledWith(8, {
        email: 'ana@example.test',
        initialPassword: 'Inicio-sintetico-123',
      }),
    );
    expect(screen.getByLabelText('Contraseña inicial')).toHaveValue('');
    expect(
      screen.getByRole('button', { name: 'Creando cuenta…' }),
    ).toBeDisabled();

    finishCreation({
      accountId: 'account-8',
      studentId: 8,
      email: 'ana@example.test',
    });
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se creó la cuenta de acceso de Ana García (ana@example.test).',
    );
    expect(
      await screen.findByText('Cuenta de acceso creada'),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Crear acceso' }),
    ).not.toBeInTheDocument();
  });

  it('limpia la contraseña también cuando falla la creación y permite reintentar', async () => {
    const user = userEvent.setup();
    accountsMock.createStudentAccount.mockRejectedValueOnce(
      new Error('El correo ya está en uso.'),
    );
    render(<StudentsPage search="" />);

    await user.click(
      await screen.findByRole('button', { name: 'Crear acceso' }),
    );
    await user.type(
      screen.getByLabelText('Correo electrónico'),
      'ana@example.test',
    );
    await user.type(
      screen.getByLabelText('Contraseña inicial'),
      'Inicio-sintetico-123',
    );
    await user.click(
      screen.getByRole('button', { name: 'Crear cuenta de acceso' }),
    );

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'El correo ya está en uso.',
    );
    expect(screen.getByLabelText('Contraseña inicial')).toHaveValue('');
    expect(
      screen.getByRole('button', { name: 'Crear cuenta de acceso' }),
    ).toBeEnabled();
  });
});
