import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { Group, Student } from '../types';
import { GlobalSearch } from './GlobalSearch';

vi.mock('../api/client', () => ({
  api: { adminSearch: vi.fn() },
}));

const student: Student = {
  id: 8,
  name: 'Ana García',
  phone: '+34600111222',
  active: true,
  groupIds: [],
  hasAccount: false,
};
const group: Group = {
  id: 12,
  name: 'Reformer inicial',
  level: 'Inicial',
  modality: 'Reformer',
  weekday: 0,
  startTime: '09:00',
  weeklySchedule: [],
  recurrence: 'Semanal',
  classType: 'group',
  capacity: 6,
  studentIds: [],
  active: true,
};

describe('búsqueda global', () => {
  beforeEach(() => {
    vi.mocked(api.adminSearch).mockReset();
  });

  it('muestra resultados de alumnos y grupos y comunica la selección', async () => {
    vi.mocked(api.adminSearch).mockResolvedValue({
      students: [student],
      groups: [group],
    });
    const onChooseStudent = vi.fn();
    const onChooseGroup = vi.fn();
    const user = userEvent.setup();
    render(
      <GlobalSearch
        onChooseStudent={onChooseStudent}
        onChooseGroup={onChooseGroup}
      />,
    );
    const input = screen.getByRole('textbox', {
      name: 'Buscar alumno o grupo',
    });
    await user.type(input, 're');

    expect(await screen.findByText('Alumnos')).toBeInTheDocument();
    expect(screen.getByText('Grupos')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Ana García/ }));
    expect(onChooseStudent).toHaveBeenCalledWith(student);
    expect(input).toHaveValue('Ana García');

    fireEvent.change(input, { target: { value: 'ref' } });
    await user.click(
      await screen.findByRole('button', { name: /Reformer inicial/ }),
    );
    expect(onChooseGroup).toHaveBeenCalledWith(group);
  });

  it('indica búsquedas vacías y fallos de API', async () => {
    vi.mocked(api.adminSearch)
      .mockResolvedValueOnce({ students: [], groups: [] })
      .mockRejectedValueOnce(new Error('fallo'));
    const user = userEvent.setup();
    render(<GlobalSearch onChooseStudent={vi.fn()} onChooseGroup={vi.fn()} />);
    const input = screen.getByRole('textbox', {
      name: 'Buscar alumno o grupo',
    });
    await user.type(input, 'xx');
    expect(
      await screen.findByText('No se encontraron alumnos ni grupos.'),
    ).toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'yy' } });
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudo completar la búsqueda.',
    );
  });

  it('no envía consultas de un solo carácter', async () => {
    const user = userEvent.setup();
    render(<GlobalSearch onChooseStudent={vi.fn()} onChooseGroup={vi.fn()} />);
    await user.type(
      screen.getByRole('textbox', { name: 'Buscar alumno o grupo' }),
      'a',
    );
    expect(api.adminSearch).not.toHaveBeenCalled();
  });
});
