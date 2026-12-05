import { useEffect, useLayoutEffect, useState } from 'react';
import { api } from './api/client';
import { AgendaPage } from './pages/AgendaPage';
import { StudentsPage } from './pages/StudentsPage';
import { GroupsPage } from './pages/GroupsPage';
import { AbsencesPage } from './pages/AbsencesPage';
import { CalendarPage } from './pages/CalendarPage';
import type { Student } from './types';

type Page = 'agenda' | 'students' | 'groups' | 'absences' | 'calendar';
type Theme = 'light' | 'dark';

const THEME_STORAGE_KEY = 'belen-pilates-theme';

function readThemePreference(): Theme {
  if (typeof window === 'undefined') return 'light';

  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY) === 'dark'
      ? 'dark'
      : 'light';
  } catch (error) {
    console.warn('No se pudo leer la preferencia de apariencia.', error);
    return 'light';
  }
}

const navigation: { id: Page; label: string; symbol: string }[] = [
  { id: 'agenda', label: 'Agenda', symbol: '◷' },
  { id: 'students', label: 'Alumnos', symbol: '○' },
  { id: 'groups', label: 'Grupos y horarios', symbol: '▦' },
  { id: 'absences', label: 'Ausencias y recuperaciones', symbol: '↻' },
  { id: 'calendar', label: 'Calendario del centro', symbol: '▤' },
];

export default function App() {
  const [page, setPage] = useState<Page>('agenda');
  const [theme, setTheme] = useState<Theme>(readThemePreference);
  const [selectedDate, setSelectedDate] = useState(() => new Date());
  const [agendaView, setAgendaView] = useState<'day' | 'week'>('day');
  const [search, setSearch] = useState('');
  const [searchResults, setSearchResults] = useState<{
    query: string;
    students: Student[];
  } | null>(null);
  const query = search.trim();
  const matches = searchResults?.query === query ? searchResults.students : [];

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch (error) {
      console.warn('No se pudo guardar la preferencia de apariencia.', error);
    }
  }, [theme]);

  useEffect(() => {
    if (!query) return;
    let active = true;
    const timer = window.setTimeout(() => {
      void api
        .students(query)
        .then((result) => {
          if (active) setSearchResults({ query, students: result.slice(0, 6) });
        })
        .catch(() => {
          if (active) setSearchResults({ query, students: [] });
        });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [query]);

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
                setSearch('');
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
          <div className="global-search-wrap">
            <label className="search-box">
              <span className="search-icon" aria-hidden="true" />
              <input
                aria-label="Buscar alumno"
                placeholder="Buscar alumno"
                value={search}
                onFocus={() => setPage('students')}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage('students');
                }}
              />
            </label>
            {query && (
              <div className="search-results">
                {matches.length ? (
                  matches.map((student) => (
                    <button
                      key={student.id}
                      type="button"
                      onClick={() => {
                        setSearch(student.name);
                        setPage('students');
                      }}
                    >
                      <strong>{student.name}</strong>
                      <span>{student.phone || 'Sin teléfono'}</span>
                    </button>
                  ))
                ) : (
                  <p>No se encontraron alumnos.</p>
                )}
              </div>
            )}
          </div>
          <button
            type="button"
            className="theme-toggle"
            aria-label="Modo oscuro"
            aria-pressed={theme === 'dark'}
            onClick={() =>
              setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
            }
          >
            <span className="theme-toggle-icon" aria-hidden="true">
              {theme === 'dark' ? '☀' : '◐'}
            </span>
            <span>Modo oscuro</span>
          </button>
          <div className="admin-chip">
            <img src="/assets/brand/logo.webp" alt="" />
            <span>
              <strong>Belén Pilates</strong>
              <small>Administración</small>
            </span>
          </div>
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
              setSearch('');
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
