import { useEffect, useLayoutEffect, useState } from 'react';
import { useAuth, AuthProvider } from './auth/AuthProvider';
import { AgendaPage } from './pages/AgendaPage';
import { StudentsPage } from './pages/StudentsPage';
import { GroupsPage } from './pages/GroupsPage';
import { AbsencesPage } from './pages/AbsencesPage';
import { CalendarPage } from './pages/CalendarPage';
import { StudioSettingsPage } from './pages/StudioSettingsPage';
import { ExportPanel } from './components/ExportPanel';
import { GlobalSearch } from './components/GlobalSearch';
import { UserMenu, type ThemePreference } from './components/UserMenu';
import { StudentPortalPage } from './pages/StudentPortalPage';
import { SignInPage } from './pages/SignInPage';
import { InitialPasswordPage } from './pages/InitialPasswordPage';
import { AdminCorrectionsPage } from './pages/AdminCorrectionsPage';

type Page =
  | 'agenda'
  | 'students'
  | 'groups'
  | 'absences'
  | 'calendar'
  | 'settings'
  | 'corrections'
  | 'exports';
const THEME_STORAGE_KEY = 'belen-pilates-theme';

function readThemePreference(): ThemePreference {
  if (typeof window === 'undefined') return 'system';

  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    return saved === 'light' || saved === 'dark' || saved === 'system'
      ? saved
      : 'system';
  } catch (error) {
    console.warn('No se pudo leer la preferencia de apariencia.', error);
    return 'system';
  }
}

const navigation: { id: Page; label: string; symbol: string }[] = [
  { id: 'exports', label: 'Copias', symbol: '⇩' },
  { id: 'agenda', label: 'Agenda', symbol: '◷' },
  { id: 'students', label: 'Alumnos', symbol: '○' },
  { id: 'groups', label: 'Grupos y horarios', symbol: '▦' },
  { id: 'absences', label: 'Ausencias y recuperaciones', symbol: '↻' },
  { id: 'calendar', label: 'Calendario del centro', symbol: '▤' },
  { id: 'settings', label: 'Ajustes', symbol: '⚙' },
];

function useThemePreference() {
  const [theme, setTheme] = useState<ThemePreference>(readThemePreference);
  const [systemDark, setSystemDark] = useState(() =>
    typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-color-scheme: dark)').matches
      : false,
  );
  const appliedTheme =
    theme === 'system' ? (systemDark ? 'dark' : 'light') : theme;

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = appliedTheme;
  }, [appliedTheme]);

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const query = window.matchMedia('(prefers-color-scheme: dark)');
    const update = (event: MediaQueryListEvent) => setSystemDark(event.matches);
    query.addEventListener?.('change', update);
    return () => query.removeEventListener?.('change', update);
  }, []);

  useEffect(() => {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch (error) {
      console.warn('No se pudo guardar la preferencia de apariencia.', error);
    }
  }, [theme]);

  return { theme, setTheme };
}

function StudentWorkspace({
  email,
  onSignOut,
}: {
  email: string;
  onSignOut: () => void;
}) {
  const { theme, setTheme } = useThemePreference();

  return (
    <div className="student-app-shell">
      <header className="student-topbar">
        <a className="brand" href="/">
          <img src="/assets/brand/logo.webp" alt="" />
          <span>
            <strong>Belén Pilates</strong>
            <small>Tu espacio</small>
          </span>
        </a>
        <UserMenu
          name={email}
          userRole="Alumno"
          theme={theme}
          onThemeChange={setTheme}
          onSignOut={onSignOut}
        />
      </header>
      <StudentPortalPage />
    </div>
  );
}

function AdminWorkspace({
  email,
  onSignOut,
}: {
  email: string;
  onSignOut: () => void;
}) {
  const [page, setPage] = useState<Page>('agenda');
  const { theme, setTheme } = useThemePreference();
  const [selectedDate, setSelectedDate] = useState(() => new Date());
  const [agendaView, setAgendaView] = useState<'day' | 'week'>('day');
  const [search, setSearch] = useState('');
  const [searchReset, setSearchReset] = useState(0);

  function clearSearch() {
    setSearch('');
    setSearchReset((value) => value + 1);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#agenda"
          onClick={(event) => {
            event.preventDefault();
            setPage('agenda');
          }}
        >
          <img src="/assets/brand/logo.webp" alt="" />
          <span>
            <strong>Belén Pilates</strong>
            <small>Gestión de pilates</small>
          </span>
        </a>
        <nav aria-label="Navegación principal" className="side-nav">
          {navigation.map((item) => (
            <button
              key={item.id}
              type="button"
              className={page === item.id ? 'active' : ''}
              aria-current={page === item.id ? 'page' : undefined}
              onClick={() => {
                setPage(item.id);
                clearSearch();
              }}
            >
              <span className="nav-symbol" aria-hidden="true">
                {item.symbol}
              </span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <strong>Agenda del centro</strong>
          <p>Consulta las clases y sus plazas disponibles.</p>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <GlobalSearch
            key={searchReset}
            onFocus={() => setPage('students')}
            onChooseStudent={(student) => {
              setSearch(student.name);
              setPage('students');
            }}
            onChooseGroup={() => {
              setSearch('');
              setPage('groups');
            }}
          />
          <UserMenu
            name={email}
            userRole="Administradora"
            theme={theme}
            onThemeChange={setTheme}
            onSignOut={onSignOut}
          />
        </header>
        {page === 'agenda' && (
          <AgendaPage
            selectedDate={selectedDate}
            view={agendaView}
            onDateChange={setSelectedDate}
            onViewChange={setAgendaView}
            onOpenAbsences={() => setPage('absences')}
          />
        )}
        {page === 'students' && <StudentsPage search={search} />}
        {page === 'groups' && <GroupsPage />}
        {page === 'absences' && <AbsencesPage />}
        {page === 'calendar' && <CalendarPage />}
        {page === 'settings' && (
          <StudioSettingsPage
            onOpenCorrections={() => setPage('corrections')}
          />
        )}
        {page === 'corrections' && <AdminCorrectionsPage />}
        {page === 'exports' && <ExportPanel />}
      </main>
      <nav className="mobile-nav" aria-label="Navegación móvil">
        {navigation.map((item) => (
          <button
            key={item.id}
            className={page === item.id ? 'active' : ''}
            type="button"
            aria-current={page === item.id ? 'page' : undefined}
            onClick={() => {
              setPage(item.id);
              clearSearch();
            }}
          >
            <span aria-hidden="true">{item.symbol}</span>
            <small>
              {item.id === 'groups'
                ? 'Grupos'
                : item.id === 'absences'
                  ? 'Ausencias'
                  : item.id === 'calendar'
                    ? 'Calendario'
                    : item.label}
            </small>
          </button>
        ))}
      </nav>
    </div>
  );
}

function AppContent() {
  const auth = useAuth();
  if (auth.status === 'loading') {
    return (
      <main className="auth-page">
        <p role="status">Comprobando la sesión…</p>
      </main>
    );
  }
  if (auth.status !== 'authenticated' || !auth.actor) {
    return <SignInPage onSignIn={auth.signIn} />;
  }
  if (auth.actor.mustChangePassword) {
    return (
      <InitialPasswordPage onChangePassword={auth.changeInitialPassword} />
    );
  }
  if (auth.actor.role === 'student') {
    return (
      <StudentWorkspace email={auth.actor.email} onSignOut={auth.signOut} />
    );
  }
  return <AdminWorkspace email={auth.actor.email} onSignOut={auth.signOut} />;
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
