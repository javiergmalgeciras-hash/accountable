import { useState } from 'react';

export type ThemePreference = 'light' | 'dark' | 'system';

type Props = {
  name: string;
  userRole: 'Administradora' | 'Alumno';
  theme: ThemePreference;
  onThemeChange: (theme: ThemePreference) => void;
  onSignOut: () => Promise<void> | void;
};

function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toLocaleUpperCase('es-ES') ?? '')
    .join('');
}

export function UserMenu({
  name,
  userRole,
  theme,
  onThemeChange,
  onSignOut,
}: Props) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');

  async function signOut() {
    setError('');
    try {
      await onSignOut();
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'No se pudo cerrar la sesión.',
      );
    }
  }

  return (
    <div className="user-menu">
      <button
        type="button"
        className="user-menu-trigger"
        aria-label="Abrir menú de usuario"
        aria-expanded={open}
        aria-controls="user-preferences"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="user-initials" aria-hidden="true">
          {initials(name)}
        </span>
        <span className="user-menu-identity">
          <strong>{name}</strong>
          <small>{userRole}</small>
        </span>
        <span aria-hidden="true">⌄</span>
      </button>
      {open && (
        <div
          className="user-preferences"
          id="user-preferences"
          aria-label="Preferencias de usuario"
        >
          <fieldset>
            <legend>Tema</legend>
            {(['light', 'dark', 'system'] as const).map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name="theme"
                  value={value}
                  checked={theme === value}
                  onChange={() => onThemeChange(value)}
                />
                <span>
                  {value === 'light'
                    ? 'Claro'
                    : value === 'dark'
                      ? 'Oscuro'
                      : 'Sistema'}
                </span>
              </label>
            ))}
          </fieldset>
          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
          <button
            className="user-signout"
            type="button"
            onClick={() => void signOut()}
          >
            Cerrar sesión
          </button>
        </div>
      )}
    </div>
  );
}
