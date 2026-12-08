import { useCallback, useEffect, useState } from 'react';
import { formatDateTime } from '../domain/dates';
import {
  portalApi,
  type PortalRecoveryOption,
  type StudentPortalData,
} from '../api/portal';

export function StudentPortalPage() {
  const [data, setData] = useState<StudentPortalData | null>(null);
  const [options, setOptions] = useState<
    Record<number, PortalRecoveryOption[]>
  >({});
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [selectedRecovery, setSelectedRecovery] = useState<{
    absence: StudentPortalData['absences'][number];
    option: PortalRecoveryOption;
  } | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setData(await portalApi.get());
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'No se pudo cargar tu portal.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void portalApi
      .get()
      .then((result) => {
        if (active) setData(result);
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(
            cause instanceof Error
              ? cause.message
              : 'No se pudo cargar tu portal.',
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function reportAbsence(sessionId: number) {
    setWorking(true);
    setError('');
    setNotice('');
    try {
      await portalApi.reportAbsence(sessionId);
      setNotice('La ausencia quedó registrada.');
      await refresh();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo registrar la ausencia.',
      );
    } finally {
      setWorking(false);
    }
  }

  async function showRecoveryOptions(absenceId: number) {
    setError('');
    try {
      const results = await portalApi.recoveryOptions(absenceId);
      setOptions((current) => ({ ...current, [absenceId]: results }));
      if (!results.length)
        setNotice('No hay clases de recuperación disponibles.');
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron cargar las clases.',
      );
    }
  }

  async function bookRecovery(absenceId: number, sessionId: number) {
    setWorking(true);
    setError('');
    setNotice('');
    try {
      await portalApi.bookRecovery(absenceId, sessionId);
      setNotice('La clase de recuperación quedó reservada.');
      setSelectedRecovery(null);
      setOptions({});
      await refresh();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo reservar la clase.',
      );
    } finally {
      setWorking(false);
    }
  }

  if (loading && !data) {
    return (
      <p className="portal-state" role="status">
        Cargando tus clases…
      </p>
    );
  }

  if (!data) {
    return (
      <div className="page-content">
        <p className="error-message" role="alert">
          {error}
        </p>
        <button className="button secondary" onClick={() => void refresh()}>
          Reintentar
        </button>
      </div>
    );
  }

  return (
    <div className="page-content student-portal">
      <header className="page-heading">
        <div>
          <p className="eyebrow">Tu espacio</p>
          <h1>Hola, {data.student.name}</h1>
          <p>Tus clases, ausencias y recuperaciones.</p>
        </div>
        <button className="button secondary" onClick={() => void refresh()}>
          Actualizar
        </button>
      </header>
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
      <section className="portal-list" aria-label="Tus clases">
        {data.sessions.map((session) => (
          <article className="panel portal-session" key={session.id}>
            <div>
              <h2>{session.group.name}</h2>
              <p>{formatDateTime(session.startsAt)}</p>
              <p>
                {session.group.level} · {session.group.modality}
              </p>
              <p>
                {session.freeSeats} plazas disponibles de {session.capacity}
              </p>
            </div>
            {session.absenceId ? (
              <span className="status-pill status-warning">
                Ausencia registrada
              </span>
            ) : session.recoveryId ? (
              <span className="status-pill status-success">
                Recuperación reservada
              </span>
            ) : (
              <button
                className="button secondary"
                disabled={working}
                onClick={() => void reportAbsence(session.id)}
              >
                Avisar ausencia
              </button>
            )}
          </article>
        ))}
        {!data.sessions.length && (
          <p className="empty-state">No hay clases en tu período actual.</p>
        )}
      </section>
      <section
        className="panel portal-absences"
        aria-labelledby="portal-absence-heading"
      >
        <h2 id="portal-absence-heading">Tus ausencias y recuperaciones</h2>
        {data.absences.map((absence) => {
          const recovery = data.recoveries.find(
            (item) => item.absenceId === absence.id,
          );
          return (
            <div className="portal-absence" key={absence.id}>
              <p>
                Ausencia en {absence.groupName} ·{' '}
                {formatDateTime(absence.sessionStartsAt)}. Avisada el{' '}
                {formatDateTime(absence.registeredAt)}
              </p>
              {recovery ? (
                <p>
                  Recuperación confirmada:{' '}
                  {formatDateTime(recovery.confirmedAt)}
                </p>
              ) : (
                <>
                  <button
                    className="button secondary"
                    disabled={working}
                    onClick={() => void showRecoveryOptions(absence.id)}
                  >
                    Buscar recuperación
                  </button>
                  {(options[absence.id] ?? []).map((option) => (
                    <div className="portal-recovery-option" key={option.id}>
                      <span>
                        {formatDateTime(option.startsAt)} · {option.group.name}{' '}
                        · {option.freeSeats} plazas
                      </span>
                      <button
                        className="button primary"
                        disabled={working}
                        onClick={() => setSelectedRecovery({ absence, option })}
                      >
                        Elegir sesión
                      </button>
                    </div>
                  ))}
                </>
              )}
            </div>
          );
        })}
        {!data.absences.length && <p>No tienes ausencias registradas.</p>}
      </section>
      {selectedRecovery && (
        <div className="dialog-backdrop" role="presentation">
          <section
            className="confirm-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="portal-recovery-confirm-title"
          >
            <h2 id="portal-recovery-confirm-title">Confirmar recuperación</h2>
            <p>
              Revisa el resumen de la ausencia y la clase que quieres reservar.
            </p>
            <div className="confirmation-summary">
              <span>
                Ausencia en {selectedRecovery.absence.groupName} ·{' '}
                {formatDateTime(selectedRecovery.absence.sessionStartsAt)}
              </span>
              <strong>
                {formatDateTime(selectedRecovery.option.startsAt)} ·{' '}
                {selectedRecovery.option.group.name}
              </strong>
              <span>
                {selectedRecovery.option.group.level} ·{' '}
                {selectedRecovery.option.group.modality}
              </span>
              <span>
                Derecho disponible hasta{' '}
                {new Intl.DateTimeFormat('es-ES', {
                  timeZone: 'UTC',
                  dateStyle: 'long',
                }).format(
                  new Date(`${selectedRecovery.absence.deadline}T12:00:00Z`),
                )}
                .
              </span>
            </div>
            <p>
              La reserva confirmada no se puede cancelar desde la aplicación.
            </p>
            <div className="form-actions">
              <button
                className="button primary"
                type="button"
                disabled={working}
                onClick={() =>
                  void bookRecovery(
                    selectedRecovery.absence.id,
                    selectedRecovery.option.id,
                  )
                }
              >
                Confirmar reserva
              </button>
              <button
                className="button secondary"
                type="button"
                disabled={working}
                onClick={() => setSelectedRecovery(null)}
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
