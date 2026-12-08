import { FormEvent, useState } from 'react';
import { api } from '../api/client';
import { eligibleAbsenceSessions } from '../api/scheduling';
import { formatSessionDateInterval } from '../domain/schedules';
import type { PilatesSession, Student } from '../types';

type Props = {
  onClose: () => void;
  onRegistered: (student: Student) => void;
};

export function QuickAbsenceDialog({ onClose, onRegistered }: Props) {
  const [query, setQuery] = useState('');
  const [matches, setMatches] = useState<Student[]>([]);
  const [student, setStudent] = useState<Student | null>(null);
  const [sessions, setSessions] = useState<PilatesSession[]>([]);
  const [selectedSession, setSelectedSession] = useState<PilatesSession | null>(
    null,
  );
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  async function searchStudents(event: FormEvent) {
    event.preventDefault();
    const search = query.trim();
    if (!search) {
      setMatches([]);
      return;
    }
    setLoading(true);
    setError('');
    try {
      setMatches((await api.students(search)).filter((item) => item.active));
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron buscar alumnos.',
      );
    } finally {
      setLoading(false);
    }
  }

  async function chooseStudent(nextStudent: Student) {
    setStudent(nextStudent);
    setMatches([]);
    setSessions([]);
    setSelectedSession(null);
    setLoading(true);
    setError('');
    try {
      setSessions(await eligibleAbsenceSessions(nextStudent.id));
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron cargar las clases elegibles.',
      );
    } finally {
      setLoading(false);
    }
  }

  async function registerAbsence() {
    if (!student || !selectedSession) return;
    setSaving(true);
    setError('');
    try {
      await api.registerAbsence(student.id, selectedSession.id);
      onRegistered(student);
      onClose();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo registrar la ausencia.',
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="dialog-backdrop" role="presentation">
      <section
        className="confirm-dialog quick-absence-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="quick-absence-dialog-title"
      >
        <h2 id="quick-absence-dialog-title">Ausencia rápida</h2>
        <p>
          Busca al alumno y elige una de sus clases con preaviso suficiente.
        </p>
        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
        <form onSubmit={(event) => void searchStudents(event)}>
          <label htmlFor="quick-absence-dialog-student">Alumno</label>
          <div className="quick-absence-search">
            <input
              id="quick-absence-dialog-student"
              autoComplete="off"
              value={query}
              placeholder="Nombre o teléfono"
              onChange={(event) => {
                setQuery(event.target.value);
                setMatches([]);
                setStudent(null);
                setSessions([]);
                setSelectedSession(null);
              }}
            />
            <button
              className="button secondary"
              type="submit"
              disabled={loading || !query.trim()}
            >
              {loading && !student ? 'Buscando…' : 'Buscar alumno'}
            </button>
          </div>
        </form>
        {matches.length > 0 && (
          <ul
            className="quick-student-results"
            aria-label="Resultados de alumnos"
          >
            {matches.map((match) => (
              <li key={match.id}>
                <button type="button" onClick={() => void chooseStudent(match)}>
                  <strong>{match.name}</strong>
                  <span>{match.phone}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {student && (
          <div className="quick-session-results" aria-live="polite">
            <h3>Clases de {student.name}</h3>
            {loading ? (
              <p role="status">Cargando clases elegibles…</p>
            ) : sessions.length === 0 ? (
              <p className="empty-inline">
                No hay clases con preaviso suficiente para este alumno.
              </p>
            ) : (
              sessions.map((session) => (
                <button
                  className="recovery-option quick-absence-session"
                  type="button"
                  key={session.id}
                  aria-pressed={selectedSession?.id === session.id}
                  onClick={() => setSelectedSession(session)}
                >
                  <span>
                    <strong>
                      {formatSessionDateInterval(
                        session.startsAt,
                        session.durationMinutes,
                      )}
                    </strong>
                    <span>
                      {session.group.name} · {session.group.level} ·{' '}
                      {session.group.modality}
                    </span>
                    <small>
                      {session.occupancy} de {session.capacity} ocupadas ·{' '}
                      {session.freeSeats}{' '}
                      {session.freeSeats === 1
                        ? 'plaza libre'
                        : 'plazas libres'}
                    </small>
                  </span>
                  {session.labels.includes('Clase puntual') && (
                    <span className="status-pill recovery">Clase puntual</span>
                  )}
                </button>
              ))
            )}
          </div>
        )}
        <div className="form-actions">
          <button
            className="button primary"
            type="button"
            disabled={!student || !selectedSession || loading || saving}
            onClick={() => void registerAbsence()}
          >
            {saving ? 'Registrando…' : 'Confirmar ausencia'}
          </button>
          <button
            className="button secondary"
            type="button"
            disabled={saving}
            onClick={onClose}
          >
            Cerrar
          </button>
        </div>
      </section>
    </div>
  );
}
