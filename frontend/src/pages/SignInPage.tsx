import { useState, type FormEvent } from 'react';

type Props = { onSignIn: (email: string, password: string) => Promise<void> };

export function SignInPage({ onSignIn }: Props) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      await onSignIn(email, password);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'No se pudo iniciar sesión.',
      );
    } finally {
      setLoading(false);
      setPassword('');
    }
  }

  return (
    <main className="auth-page">
      <section className="panel auth-card" aria-labelledby="signin-heading">
        <img src="/assets/brand/logo.webp" alt="" />
        <p className="eyebrow">Belén Pilates</p>
        <h1 id="signin-heading">Iniciar sesión</h1>
        <p>Accede a las herramientas de tu escuela.</p>
        <form onSubmit={(event) => void submit(event)}>
          <label>
            Correo electrónico
            <input
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          <label>
            Contraseña
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
          <button className="button primary" disabled={loading} type="submit">
            {loading ? 'Comprobando…' : 'Entrar'}
          </button>
        </form>
        <p className="auth-note">
          No hay registro público. La Administradora crea las cuentas de acceso.
        </p>
      </section>
    </main>
  );
}
