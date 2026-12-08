import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { policyApi } from '../api/policy';

export function StudioSettingsPage({
  onOpenCorrections,
}: {
  onOpenCorrections?: () => void;
}) {
  const [noticeHours, setNoticeHours] = useState('24');
  const [recoveryDays, setRecoveryDays] = useState('7');
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const policy = await policyApi.recoveryPolicy();
      setNoticeHours(String(policy.noticeHours));
      setRecoveryDays(String(policy.recoveryDays));
      setLoaded(true);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron cargar los ajustes del centro.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void policyApi
      .recoveryPolicy()
      .then((policy) => {
        if (!active) return;
        setNoticeHours(String(policy.noticeHours));
        setRecoveryDays(String(policy.recoveryDays));
        setLoaded(true);
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(
            cause instanceof Error
              ? cause.message
              : 'No se pudieron cargar los ajustes del centro.',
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

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const policy = await policyApi.updateRecoveryPolicy({
        noticeHours: Number(noticeHours),
        recoveryDays: Number(recoveryDays),
        reason: reason.trim(),
      });
      setNoticeHours(String(policy.noticeHours));
      setRecoveryDays(String(policy.recoveryDays));
      setReason('');
      setNotice('La política se guardó. Solo afectará las ausencias nuevas.');
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron guardar los ajustes.',
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page-content">
      <header className="page-heading">
        <div>
          <h1>Ajustes del centro</h1>
          <p>Define el preaviso y el plazo para las recuperaciones.</p>
        </div>
        {onOpenCorrections && (
          <button
            className="button secondary"
            type="button"
            onClick={onOpenCorrections}
          >
            Correcciones administrativas
          </button>
        )}
      </header>
      <section
        className="panel settings-panel"
        aria-labelledby="policy-heading"
      >
        <h2 id="policy-heading">Política de ausencias y recuperaciones</h2>
        {loading ? (
          <p role="status">Cargando ajustes…</p>
        ) : !loaded ? (
          <div>
            <p className="error-message" role="alert">
              {error}
            </p>
            <button
              className="button secondary"
              type="button"
              onClick={() => void load()}
            >
              Reintentar
            </button>
          </div>
        ) : (
          <form onSubmit={(event) => void save(event)}>
            <label>
              Preaviso mínimo (horas)
              <input
                aria-label="Preaviso mínimo (horas)"
                type="number"
                min="0"
                step="1"
                required
                value={noticeHours}
                onChange={(event) => setNoticeHours(event.target.value)}
              />
            </label>
            <label>
              Plazo de recuperación (días naturales)
              <input
                aria-label="Plazo de recuperación (días naturales)"
                type="number"
                min="1"
                step="1"
                required
                value={recoveryDays}
                onChange={(event) => setRecoveryDays(event.target.value)}
              />
            </label>
            <label>
              Motivo del cambio
              <textarea
                aria-label="Motivo del cambio"
                minLength={1}
                maxLength={1000}
                required
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />
            </label>
            <p className="form-hint">
              Los derechos ya creados conservan las condiciones originales.
            </p>
            <button
              className="button primary"
              type="submit"
              disabled={loading || saving}
            >
              {saving ? 'Guardando…' : 'Guardar ajustes'}
            </button>
          </form>
        )}
        {loaded && error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className="success-message" role="status">
            {notice}
          </p>
        )}
      </section>
    </div>
  );
}
