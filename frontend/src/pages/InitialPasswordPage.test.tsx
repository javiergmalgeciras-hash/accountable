import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { InitialPasswordPage } from './InitialPasswordPage';

describe('InitialPasswordPage', () => {
  it('impide enviar claves distintas', () => {
    const onChangePassword = vi.fn();
    render(<InitialPasswordPage onChangePassword={onChangePassword} />);
    fireEvent.change(screen.getByLabelText('Nueva contraseña'), {
      target: { value: 'una-clave' },
    });
    fireEvent.change(screen.getByLabelText('Repite la contraseña'), {
      target: { value: 'otra-clave' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }));

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Las contraseñas no coinciden.',
    );
    expect(onChangePassword).not.toHaveBeenCalled();
  });

  it('actualiza la contraseña confirmada y comunica fallos', async () => {
    const onChangePassword = vi
      .fn()
      .mockRejectedValueOnce(new Error('Contraseña no válida'))
      .mockResolvedValueOnce(undefined);
    render(<InitialPasswordPage onChangePassword={onChangePassword} />);
    const input = screen.getByLabelText('Nueva contraseña');
    const confirmation = screen.getByLabelText('Repite la contraseña');

    fireEvent.change(input, { target: { value: 'clave-segura' } });
    fireEvent.change(confirmation, { target: { value: 'clave-segura' } });
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Contraseña no válida',
    );

    fireEvent.change(input, { target: { value: 'clave-nueva' } });
    fireEvent.change(confirmation, { target: { value: 'clave-nueva' } });
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }));
    expect(onChangePassword).toHaveBeenLastCalledWith('clave-nueva');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
