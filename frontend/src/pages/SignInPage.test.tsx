import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { SignInPage } from './SignInPage';

describe('SignInPage', () => {
  it('envía el correo y la contraseña y limpia el campo de clave', async () => {
    const user = userEvent.setup();
    const onSignIn = vi.fn().mockResolvedValue(undefined);
    render(<SignInPage onSignIn={onSignIn} />);

    await user.type(
      screen.getByLabelText('Correo electrónico'),
      'ana@example.test',
    );
    await user.type(screen.getByLabelText('Contraseña'), 'secreta');
    await user.click(screen.getByRole('button', { name: 'Entrar' }));

    expect(onSignIn).toHaveBeenCalledWith('ana@example.test', 'secreta');
    expect(await screen.findByLabelText('Contraseña')).toHaveValue('');
  });

  it('presenta el error devuelto por el servicio y permite reintentar', async () => {
    const onSignIn = vi
      .fn()
      .mockRejectedValueOnce(new Error('Credenciales incorrectas'))
      .mockResolvedValueOnce(undefined);
    render(<SignInPage onSignIn={onSignIn} />);

    fireEvent.change(screen.getByLabelText('Correo electrónico'), {
      target: { value: 'ana@example.test' },
    });
    fireEvent.change(screen.getByLabelText('Contraseña'), {
      target: { value: 'secreta' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Credenciales incorrectas',
    );
    fireEvent.change(screen.getByLabelText('Contraseña'), {
      target: { value: 'correcta' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }));

    expect(onSignIn).toHaveBeenLastCalledWith('ana@example.test', 'correcta');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
