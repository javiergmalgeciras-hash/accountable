import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { Group, Student } from '../types';

type SearchResults = { students: Student[]; groups: Group[] };

type Props = {
  onChooseStudent: (student: Student) => void;
  onChooseGroup: (group: Group) => void;
  onFocus?: () => void;
};

export function GlobalSearch({
  onChooseStudent,
  onChooseGroup,
  onFocus,
}: Props) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResults | null>(null);
  const [error, setError] = useState('');
  const term = query.trim();

  useEffect(() => {
    if (term.length < 2) return;
    let active = true;
    const timer = window.setTimeout(() => {
      void api
        .adminSearch(term)
        .then((value) => {
          if (active) {
            setResults({
              students: value.students.slice(0, 6),
              groups: value.groups.slice(0, 6),
            });
            setError('');
          }
        })
        .catch(() => {
          if (active) {
            setResults({ students: [], groups: [] });
            setError('No se pudo completar la búsqueda.');
          }
        });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [term]);

  const hasResults = Boolean(
    results?.students.length || results?.groups.length,
  );

  return (
    <div className="global-search-wrap">
      <label className="search-box">
        <span className="search-icon" aria-hidden="true" />
        <input
          aria-label="Buscar alumno o grupo"
          placeholder="Buscar alumno o grupo"
          value={query}
          onFocus={onFocus}
          onChange={(event) => {
            setQuery(event.target.value);
            setResults(null);
            setError('');
          }}
        />
      </label>
      {term.length >= 2 && results && (
        <div
          className="search-results"
          role="region"
          aria-label="Resultados de búsqueda"
        >
          {error ? (
            <p role="alert">{error}</p>
          ) : hasResults ? (
            <>
              {results.students.length > 0 && (
                <section aria-label="Alumnos">
                  <h2>Alumnos</h2>
                  {results.students.map((student) => (
                    <button
                      key={student.id}
                      type="button"
                      onClick={() => {
                        setQuery(student.name);
                        setResults(null);
                        onChooseStudent(student);
                      }}
                    >
                      <strong>{student.name}</strong>
                      <span>{student.phone}</span>
                    </button>
                  ))}
                </section>
              )}
              {results.groups.length > 0 && (
                <section aria-label="Grupos">
                  <h2>Grupos</h2>
                  {results.groups.map((group) => (
                    <button
                      key={group.id}
                      type="button"
                      onClick={() => {
                        setQuery(group.name);
                        setResults(null);
                        onChooseGroup(group);
                      }}
                    >
                      <strong>{group.name}</strong>
                      <span>
                        {group.level} · {group.modality}
                      </span>
                    </button>
                  ))}
                </section>
              )}
            </>
          ) : (
            <p>No se encontraron alumnos ni grupos.</p>
          )}
        </div>
      )}
    </div>
  );
}
