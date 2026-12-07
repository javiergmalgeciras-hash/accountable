import { useState, type FormEvent } from 'react';

type Props = { onChangePassword: (password: string) => Promise<void> };

export function InitialPasswordPage({ onChangePassword }: Props) {
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password !== confirmation) {
      setError('Las contraseñas no coinciden.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      await onChangePassword(password);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo cambiar la contraseña.',
      );
    } finally {
      setLoading(false);
      setPassword('');
      setConfirmation('');
    }
  }

  return (
    <main className="auth-page">
      <section className="panel auth-card" aria-labelledby="password-heading">
        <p className="eyebrow">Primer acceso</p>
        <h1 id="password-heading">Cambia la contraseña inicial</h1>
        <p>Este paso es obligatorio antes de consultar la aplicación.</p>
        <form onSubmit={(event) => void submit(event)}>
          <label>
            Nueva contraseña
            <input
              type="password"
              autoComplete="new-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          <label>
            Repite la contraseña
            <input
              type="password"
              autoComplete="new-password"
              required
              value={confirmation}
              onChange={(event) => setConfirmation(event.target.value)}
            />
          </label>
          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
          <button className="button primary" disabled={loading} type="submit">
            {loading ? 'Actualizando…' : 'Cambiar contraseña'}
          </button>
        </form>
      </section>
    </main>
  );
}
