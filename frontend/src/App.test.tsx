import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import type { Student } from './types';

const apiMock = vi.hoisted(() => ({ adminSearch: vi.fn(), signOut: vi.fn() }));
const themeStorageKey = 'belen-pilates-theme';

vi.mock('./api/client', () => ({ api: apiMock }));
vi.mock('./auth/AuthProvider', () => ({
  AuthProvider: ({ children }: { children: ReactNode }) => children,
  useAuth: () => ({
    status: 'authenticated',
    actor: {
      email: 'admin@example.test',
      role: 'administrator',
      studentId: null,
      mustChangePassword: false,
    },
    signIn: vi.fn(),
    signOut: apiMock.signOut,
    changeInitialPassword: vi.fn(),
  }),
}));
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
vi.mock('./components/ExportPanel', () => ({
  ExportPanel: () => <div>Contenido de copias</div>,
}));
vi.mock('./pages/StudioSettingsPage', () => ({
  StudioSettingsPage: ({
    onOpenCorrections,
  }: {
    onOpenCorrections?: () => void;
  }) => (
    <div>
      Contenido de ajustes
      <button onClick={onOpenCorrections}>Correcciones administrativas</button>
    </div>
  ),
}));
vi.mock('./pages/AdminCorrectionsPage', () => ({
  AdminCorrectionsPage: () => <div>Contenido de correcciones</div>,
}));

const student: Student = {
  id: 2,
  name: 'Ana García',
  phone: '600 000 000',
  active: true,
  groupIds: [],
  hasAccount: false,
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
    apiMock.adminSearch.mockReset();
    apiMock.adminSearch.mockResolvedValue({ students: [student], groups: [] });
    apiMock.signOut.mockReset().mockResolvedValue(undefined);
    installLocalStorage();
    document.documentElement.removeAttribute('data-theme');
  });

  it('persiste los temas claro y oscuro desde el menú de usuario', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(
      screen.getByRole('button', { name: 'Abrir menú de usuario' }),
    );
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('system');

    await user.click(screen.getByRole('radio', { name: 'Oscuro' }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('dark');

    await user.click(screen.getByRole('radio', { name: 'Claro' }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('light');
  });

  it('restaura el modo oscuro y mantiene el control en todas las áreas', () => {
    window.localStorage.setItem(themeStorageKey, 'dark');
    render(<App />);

    const nav = screen.getByRole('navigation', {
      name: 'Navegación principal',
    });
    const userMenuButton = screen.getByRole('button', {
      name: 'Abrir menú de usuario',
    });
    const navButtons = [
      'Alumnos',
      'Copias',
      'Ajustes',
      'Grupos y horarios',
      'Ausencias y recuperaciones',
      'Calendario del centro',
      'Agenda',
    ].map((label) => within(nav).getByRole('button', { name: label }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');

    for (const button of navButtons) {
      fireEvent.click(button);
      expect(userMenuButton).toBeVisible();
      expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    }
  }, 10_000);

  it('usa la preferencia del sistema ante una preferencia desconocida', () => {
    window.localStorage.setItem(themeStorageKey, 'system');
    render(<App />);

    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(window.localStorage.getItem(themeStorageKey)).toBe('system');
  });

  it('sigue los cambios de prefers-color-scheme cuando el tema es Sistema', async () => {
    let update: ((event: MediaQueryListEvent) => void) | undefined;
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      value: vi.fn(() => ({
        matches: false,
        addEventListener: (_type: string, listener: typeof update) => {
          update = listener;
        },
        removeEventListener: vi.fn(),
      })),
    });
    const user = userEvent.setup();
    render(<App />);
    await user.click(
      screen.getByRole('button', { name: 'Abrir menú de usuario' }),
    );
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    await user.click(screen.getByRole('radio', { name: 'Sistema' }));

    act(() => update?.({ matches: true } as MediaQueryListEvent));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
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
    await user.click(
      within(screen.getByRole('navigation', { name: /principal/ })).getByRole(
        'button',
        { name: 'Copias' },
      ),
    );
    expect(screen.getByText('Contenido de copias')).toBeInTheDocument();
    await user.click(
      within(screen.getByRole('navigation', { name: /principal/ })).getByRole(
        'button',
        { name: 'Ajustes' },
      ),
    );
    expect(screen.getByText('Contenido de ajustes')).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: 'Correcciones administrativas' }),
    );
    expect(screen.getByText('Contenido de correcciones')).toBeInTheDocument();
  });

  it('busca con retraso y abre la ficha del alumno seleccionado', async () => {
    const user = userEvent.setup();
    render(<App />);
    const input = screen.getByRole('textbox', {
      name: 'Buscar alumno o grupo',
    });
    await user.type(input, 'Ana');

    const result = await screen.findByRole('button', { name: /Ana García/ });
    expect(apiMock.adminSearch).toHaveBeenCalledWith('Ana');
    await user.click(result);

    expect(
      screen.getByText('Contenido de alumnos: Ana García'),
    ).toBeInTheDocument();
    expect(input).toHaveValue('Ana García');
  });

  it('muestra el estado vacío si la búsqueda no encuentra alumnos o falla la API', async () => {
    const user = userEvent.setup();
    apiMock.adminSearch
      .mockResolvedValueOnce({ students: [], groups: [] })
      .mockRejectedValueOnce(new Error('fallo'));
    render(<App />);
    const input = screen.getByRole('textbox', {
      name: 'Buscar alumno o grupo',
    });

    await user.type(input, 'Desconocida');
    expect(
      await screen.findByText('No se encontraron alumnos ni grupos.'),
    ).toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'Otra' } });
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudo completar la búsqueda.',
    );
    await waitFor(() =>
      expect(apiMock.adminSearch).toHaveBeenLastCalledWith('Otra'),
    );
  });

  it('borra el texto de búsqueda al cambiar manualmente de área', async () => {
    const user = userEvent.setup();
    render(<App />);
    const input = screen.getByRole('textbox', {
      name: 'Buscar alumno o grupo',
    });
    await user.type(input, 'Ana');
    await screen.findByRole('button', { name: /Ana García/ });
    await user.click(
      within(
        screen.getByRole('navigation', { name: 'Navegación principal' }),
      ).getByRole('button', { name: 'Grupos y horarios' }),
    );

    expect(
      screen.getByRole('textbox', { name: 'Buscar alumno o grupo' }),
    ).toHaveValue('');
    expect(screen.getByText('Contenido de grupos')).toBeInTheDocument();
  });
});
