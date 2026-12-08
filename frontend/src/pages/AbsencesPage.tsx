import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { bookingsApi } from '../api/bookings';
import { formatDateTime } from '../domain/dates';
import { formatSessionDateInterval } from '../domain/schedules';
import type {
  AbsenceRecord,
  PilatesSession,
  RecoveryOption,
  Student,
} from '../types';

export function AbsencesPage() {
  const [absences, setAbsences] = useState<AbsenceRecord[]>([]);
  const [options, setOptions] = useState<Record<number, RecoveryOption[]>>({});
  const [searching, setSearching] = useState<number | null>(null);
  const [selected, setSelected] = useState<{
    absence: AbsenceRecord;
    option: RecoveryOption;
  } | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [studentSearch, setStudentSearch] = useState('');
  const [studentMatches, setStudentMatches] = useState<Student[]>([]);
  const [quickStudent, setQuickStudent] = useState<Student | null>(null);
  const [quickSessions, setQuickSessions] = useState<PilatesSession[]>([]);
  const [quickLoading, setQuickLoading] = useState(false);
  const [quickSession, setQuickSession] = useState<PilatesSession | null>(null);

  useEffect(() => {
    let active = true;
    void bookingsApi
      .absences()
      .then((result) => {
        if (active) {
          setAbsences(result);
          setError('');
        }
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(
            cause instanceof Error
              ? cause.message
              : 'No se pudieron cargar las ausencias.',
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function load() {
    try {
      setAbsences(await bookingsApi.absences());
      setError('');
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron cargar las ausencias.',
      );
    }
  }

  async function searchStudents() {
    const query = studentSearch.trim();
    if (!query) {
      setStudentMatches([]);
      return;
    }
    setQuickLoading(true);
    setError('');
    try {
      setStudentMatches((await api.students(query)).slice(0, 8));
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron buscar alumnos.',
      );
    } finally {
      setQuickLoading(false);
    }
  }

  async function chooseStudent(student: Student) {
    setQuickStudent(student);
    setStudentMatches([]);
    setQuickLoading(true);
    setError('');
    try {
      setQuickSessions(await api.studentSessions(student.id));
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron cargar las clases del alumno.',
      );
    } finally {
      setQuickLoading(false);
    }
  }

  async function confirmQuickAbsence() {
    if (!quickStudent || !quickSession) return;
    setQuickLoading(true);
    setError('');
    try {
      await bookingsApi.registerAbsence(quickStudent.id, quickSession.id);
      setNotice(`Ausencia registrada para ${quickStudent.name}.`);
      setQuickStudent(null);
      setQuickSessions([]);
      setQuickSession(null);
      await load();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo registrar la ausencia.',
      );
    } finally {
      setQuickLoading(false);
    }
  }

  async function findOptions(absence: AbsenceRecord) {
    setSearching(absence.id);
    setError('');
    try {
      const recoveryOptions = await bookingsApi.recoveryOptions(absence.id);
      setOptions((current) => ({ ...current, [absence.id]: recoveryOptions }));
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron buscar recuperaciones.',
      );
    } finally {
      setSearching(null);
    }
  }

  async function confirm() {
    if (!selected) return;
    try {
      await bookingsApi.bookRecovery(selected.absence.id, selected.option.id);
      setNotice(
        `Recuperación confirmada para ${selected.absence.studentName}.`,
      );
      setSelected(null);
      setOptions({});
      await load();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo reservar la recuperación.',
      );
    }
  }

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Ausencias y recuperaciones</h1>
          <p>Revisa el preaviso y encuentra clases compatibles con plaza.</p>
        </div>
        <span className="count-label">
          {absences.length} ausencias registradas
        </span>
      </div>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="success-message" role="status">
          {notice}
        </p>
      )}
      <section
        className="panel quick-absence"
        aria-labelledby="quick-absence-title"
      >
        <div>
          <h2 id="quick-absence-title">Ausencia rápida</h2>
          <p>Busca un alumno y elige una de sus clases futuras.</p>
        </div>
        <div className="quick-absence-search">
          <label htmlFor="quick-absence-student">Alumno</label>
          <div>
            <input
              id="quick-absence-student"
              value={studentSearch}
              placeholder="Nombre o teléfono"
              onChange={(event) => {
                setStudentSearch(event.target.value);
                setStudentMatches([]);
                setQuickStudent(null);
                setQuickSessions([]);
              }}
            />
            <button
              className="button secondary"
              type="button"
              disabled={quickLoading || !studentSearch.trim()}
              onClick={() => void searchStudents()}
            >
              {quickLoading && !quickStudent ? 'Buscando…' : 'Buscar alumno'}
            </button>
          </div>
        </div>
        {studentMatches.length > 0 && (
          <ul
            className="quick-student-results"
            aria-label="Resultados de alumnos"
          >
            {studentMatches.map((student) => (
              <li key={student.id}>
                <button
                  type="button"
                  onClick={() => void chooseStudent(student)}
                >
                  <strong>{student.name}</strong>
                  <span>{student.phone}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {quickStudent && (
          <div className="quick-session-results" aria-live="polite">
            <h3>Clases de {quickStudent.name}</h3>
            {quickLoading ? (
              <p role="status">Cargando clases…</p>
            ) : quickSessions.length === 0 ? (
              <p className="empty-inline">No hay clases futuras elegibles.</p>
            ) : (
              quickSessions.map((session) => (
                <div className="recovery-option" key={session.id}>
                  <div>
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
                  </div>
                  <button
                    className="button primary small"
                    type="button"
                    onClick={() => setQuickSession(session)}
                  >
                    Registrar ausencia
                  </button>
                </div>
              ))
            )}
          </div>
        )}
      </section>
      <section className="absence-list" aria-label="Ausencias registradas">
        {absences.length === 0 ? (
          <div className="panel empty-state">
            <h2>No hay ausencias registradas</h2>
            <p>
              Registra una ausencia desde el detalle de una sesión con 24 horas
              de antelación.
            </p>
          </div>
        ) : (
          absences.map((absence) => (
            <article className="panel absence-card" key={absence.id}>
              <div className="absence-top">
                <div>
                  <h2>{absence.studentName}</h2>
                  <p>
                    {absence.groupName} · {absence.level} · {absence.modality}
                  </p>
                </div>
                <span className="status-pill absence">Ausencia</span>
              </div>
              <dl className="absence-facts">
                <div>
                  <dt>Clase original</dt>
                  <dd>
                    {formatSessionDateInterval(
                      absence.sessionStartsAt,
                      absence.sessionDurationMinutes,
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Registrada</dt>
                  <dd>{formatDateTime(absence.registeredAt)}</dd>
                </div>
                <div>
                  <dt>Recuperaciones</dt>
                  <dd>
                    {absence.recoveryCount
                      ? `${absence.recoveryCount} confirmada${absence.recoveryCount === 1 ? '' : 's'}`
                      : 'Ninguna confirmada'}
                  </dd>
                </div>
              </dl>
              <button
                className="button secondary"
                type="button"
                onClick={() => void findOptions(absence)}
                disabled={searching !== null}
              >
                {searching === absence.id
                  ? 'Buscando sesiones…'
                  : 'Buscar recuperación'}
              </button>
              {options[absence.id] && (
                <div className="recovery-options">
                  <h3>Sesiones compatibles</h3>
                  <p className="muted">
                    Mismo nivel y modalidad, con plaza libre hasta el{' '}
                    {new Intl.DateTimeFormat('es-ES', {
                      day: 'numeric',
                      month: 'long',
                    }).format(new Date(`${absence.deadline}T12:00:00`))}{' '}
                    incluido.
                  </p>
                  {options[absence.id].length === 0 ? (
                    <p className="empty-inline">
                      No hay sesiones con plaza dentro del plazo.
                    </p>
                  ) : (
                    options[absence.id].map((option) => (
                      <div className="recovery-option" key={option.id}>
                        <div>
                          <strong>
                            {formatSessionDateInterval(
                              option.startsAt,
                              option.durationMinutes,
                            )}
                          </strong>
                          <span>
                            {option.group.name} · {option.group.level} ·{' '}
                            {option.group.modality}
                          </span>
                          <small>
                            {option.occupancy} de {option.capacity} ocupadas ·{' '}
                            {option.freeSeats}{' '}
                            {option.freeSeats === 1
                              ? 'plaza libre'
                              : 'plazas libres'}
                          </small>
                        </div>
                        <button
                          className="button primary small"
                          type="button"
                          onClick={() => setSelected({ absence, option })}
                        >
                          Elegir sesión
                        </button>
                      </div>
                    ))
                  )}
                </div>
              )}
            </article>
          ))
        )}
      </section>
      {selected && (
        <div className="dialog-backdrop" role="presentation">
          <section
            className="confirm-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="confirm-title"
          >
            <h2 id="confirm-title">Confirmar recuperación</h2>
            <p>
              Se reservará una plaza para{' '}
              <strong>{selected.absence.studentName}</strong> en esta sesión:
            </p>
            <div className="confirmation-summary">
              <strong>
                {formatSessionDateInterval(
                  selected.option.startsAt,
                  selected.option.durationMinutes,
                )}
              </strong>
              <span>
                {selected.option.group.name} · {selected.option.group.level} ·{' '}
                {selected.option.group.modality}
              </span>
              <span>
                {selected.option.freeSeats} plazas libres antes de reservar
              </span>
            </div>
            <p>
              La reserva confirmada no se puede cancelar desde la aplicación.
            </p>
            <div className="form-actions">
              <button
                className="button primary"
                type="button"
                onClick={() => void confirm()}
              >
                Confirmar reserva
              </button>
              <button
                className="button secondary"
                type="button"
                onClick={() => setSelected(null)}
              >
                Volver
              </button>
            </div>
          </section>
        </div>
      )}
      {quickSession && quickStudent && (
        <div className="dialog-backdrop" role="presentation">
          <section
            className="confirm-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="quick-absence-confirm-title"
          >
            <h2 id="quick-absence-confirm-title">Confirmar ausencia</h2>
            <p>
              Se registrará la ausencia de <strong>{quickStudent.name}</strong>{' '}
              en:
            </p>
            <p>
              <strong>{quickSession.group.name}</strong> ·{' '}
              {formatSessionDateInterval(
                quickSession.startsAt,
                quickSession.durationMinutes,
              )}
            </p>
            <div className="form-actions">
              <button
                className="button primary"
                type="button"
                disabled={quickLoading}
                onClick={() => void confirmQuickAbsence()}
              >
                Confirmar ausencia
              </button>
              <button
                className="button secondary"
                type="button"
                onClick={() => setQuickSession(null)}
              >
                Volver
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
