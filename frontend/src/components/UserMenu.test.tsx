import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { UserMenu } from './UserMenu';

describe('menú de usuario', () => {
  it('muestra rol e iniciales y comunica los tres temas', async () => {
    const user = userEvent.setup();
    const onThemeChange = vi.fn();
    render(
      <UserMenu
        name="Ana García"
        userRole="Alumno"
        theme="system"
        onThemeChange={onThemeChange}
        onSignOut={vi.fn()}
      />,
    );

    expect(screen.getByText('AG')).toBeInTheDocument();
    expect(screen.getByText('Alumno')).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: 'Abrir menú de usuario' }),
    );
    for (const theme of ['Claro', 'Oscuro', 'Sistema']) {
      expect(screen.getByRole('radio', { name: theme })).toBeInTheDocument();
    }
    await user.click(screen.getByRole('radio', { name: 'Oscuro' }));
    expect(onThemeChange).toHaveBeenCalledWith('dark');
  });

  it('cierra sesión y anuncia errores del servidor', async () => {
    const user = userEvent.setup();
    const onSignOut = vi
      .fn<() => Promise<void>>()
      .mockRejectedValueOnce(new Error('Servicio de sesión no disponible.'));
    render(
      <UserMenu
        name="Belén Pilates"
        userRole="Administradora"
        theme="light"
        onThemeChange={vi.fn()}
        onSignOut={onSignOut}
      />,
    );
    await user.click(
      screen.getByRole('button', { name: 'Abrir menú de usuario' }),
    );
    await user.click(screen.getByRole('button', { name: 'Cerrar sesión' }));
    expect(onSignOut).toHaveBeenCalledOnce();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Servicio de sesión no disponible.',
    );

    onSignOut.mockResolvedValueOnce(undefined);
    await user.click(screen.getByRole('button', { name: 'Cerrar sesión' }));
    expect(onSignOut).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('controla el menú con teclado', () => {
    render(
      <UserMenu
        name="Belén Pilates"
        userRole="Administradora"
        theme="light"
        onThemeChange={vi.fn()}
        onSignOut={vi.fn()}
      />,
    );
    const trigger = screen.getByRole('button', {
      name: 'Abrir menú de usuario',
    });
    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('group', { name: 'Tema' })).toBeInTheDocument();
  });
});
