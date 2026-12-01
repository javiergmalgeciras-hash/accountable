import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import type { Student } from './types';

const apiMock = vi.hoisted(() => ({ students: vi.fn() }));

vi.mock('./api/client', () => ({ api: apiMock }));
vi.mock('./pages/AgendaPage', () => ({
  AgendaPage: () => <div>Contenido de agenda</div>,
}));
vi.mock('./pages/StudentsPage', () => ({
  StudentsPage: ({ search }: { search: string }) => (
    <div>Contenido de alumnos: {search || 'sin filtro'}</div>
  ),
}));
vi.mock('./pages/GroupsPage', () => ({
  GroupsPage: () => <div>Contenido de grupos</div>,
}));
vi.mock('./pages/AbsencesPage', () => ({
  AbsencesPage: () => <div>Contenido de ausencias</div>,
}));
vi.mock('./pages/CalendarPage', () => ({
  CalendarPage: () => <div>Contenido de calendario</div>,
}));

const student: Student = {
  id: 2,
  name: 'Ana García',
  phone: '600 000 000',
  active: true,
  groupIds: [],
};

describe('navegación y búsqueda global', () => {
  beforeEach(() => {
    apiMock.students.mockReset();
    apiMock.students.mockResolvedValue([student]);
  });

  it('abre Agenda al iniciar y permite navegar por las áreas del centro', async () => {
    const user = userEvent.setup();
    render(<App />);

    expect(screen.getByText('Contenido de agenda')).toBeInTheDocument();
    await user.click(
      within(
        screen.getByRole('navigation', { name: 'Navegación principal' }),
      ).getByRole('button', { name: 'Grupos y horarios' }),
    );
    expect(screen.getByText('Contenido de grupos')).toBeInTheDocument();

    await user.click(
      within(
        screen.getByRole('navigation', { name: 'Navegación principal' }),
      ).getByRole('button', { name: 'Ausencias y recuperaciones' }),
    );
    expect(screen.getByText('Contenido de ausencias')).toBeInTheDocument();

    await user.click(
      within(
        screen.getByRole('navigation', { name: 'Navegación principal' }),
      ).getByRole('button', { name: 'Calendario del centro' }),
    );
    expect(screen.getByText('Contenido de calendario')).toBeInTheDocument();
  });

  it('busca con retraso y abre la ficha del alumno seleccionado', async () => {
    const user = userEvent.setup();
    render(<App />);
    const input = screen.getByRole('textbox', { name: 'Buscar alumno' });
    await user.type(input, 'Ana');

    const result = await screen.findByRole('button', { name: /Ana García/ });
    expect(apiMock.students).toHaveBeenCalledWith('Ana');
    await user.click(result);

    expect(
      screen.getByText('Contenido de alumnos: Ana García'),
    ).toBeInTheDocument();
    expect(input).toHaveValue('Ana García');
  });

  it('muestra el estado vacío si la búsqueda no encuentra alumnos o falla la API', async () => {
    const user = userEvent.setup();
    apiMock.students
      .mockResolvedValueOnce([])
      .mockRejectedValueOnce(new Error('fallo'));
    render(<App />);
    const input = screen.getByRole('textbox', { name: 'Buscar alumno' });

    await user.type(input, 'Desconocida');
    expect(
      await screen.findByText('No se encontraron alumnos.'),
    ).toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'Otra' } });
    expect(
      await screen.findByText('No se encontraron alumnos.'),
    ).toBeInTheDocument();
    await waitFor(() =>
      expect(apiMock.students).toHaveBeenLastCalledWith('Otra'),
    );
  });

  it('borra el texto de búsqueda al cambiar manualmente de área', async () => {
    const user = userEvent.setup();
    render(<App />);
    const input = screen.getByRole('textbox', { name: 'Buscar alumno' });
    await user.type(input, 'Ana');
    await screen.findByRole('button', { name: /Ana García/ });
    await user.click(
      within(
        screen.getByRole('navigation', { name: 'Navegación principal' }),
      ).getByRole('button', { name: 'Grupos y horarios' }),
    );

    expect(input).toHaveValue('');
    expect(screen.getByText('Contenido de grupos')).toBeInTheDocument();
  });
});
