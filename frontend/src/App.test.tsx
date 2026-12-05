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
const themeStorageKey = 'belen-pilates-theme';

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

function installLocalStorage(): void {
  const values = new Map<string, string>();
  const storage: Storage = {
    get length() {
      return values.size;
    },
    clear: () => values.clear(),
    getItem: (key) => values.get(key) ?? null,
    key: (index) => Array.from(values.keys())[index] ?? null,
    removeItem: (key) => values.delete(key),
    setItem: (key, value) => values.set(key, String(value)),
  };

  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: storage,
  });
}

describe('navegación y búsqueda global', () => {
  beforeEach(() => {
    apiMock.students.mockReset();
    apiMock.students.mockResolvedValue([student]);
    installLocalStorage();
    document.documentElement.removeAttribute('data-theme');
  });

  it('inicia en modo claro y persiste el cambio manual de apariencia', async () => {
    const user = userEvent.setup();
    render(<App />);

    const toggle = screen.getByRole('button', { name: 'Modo oscuro' });
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('light');

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'true');
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('dark');

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('light');
  });

  it('restaura el modo oscuro y mantiene el control en todas las áreas', async () => {
    const user = userEvent.setup();
    window.localStorage.setItem(themeStorageKey, 'dark');
    render(<App />);

    const nav = screen.getByRole('navigation', {
      name: 'Navegación principal',
    });
    const toggle = screen.getByRole('button', { name: 'Modo oscuro' });
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(toggle).toHaveAttribute('aria-pressed', 'true');

    for (const label of [
      'Alumnos',
      'Grupos y horarios',
      'Ausencias y recuperaciones',
      'Calendario del centro',
      'Agenda',
    ]) {
      await user.click(within(nav).getByRole('button', { name: label }));
      expect(toggle).toBeVisible();
      expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    }
  });

  it('usa modo claro ante una preferencia desconocida', () => {
    window.localStorage.setItem(themeStorageKey, 'system');
    render(<App />);

    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('light');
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
