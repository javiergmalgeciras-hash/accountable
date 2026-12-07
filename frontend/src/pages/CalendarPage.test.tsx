import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { CalendarPage } from './CalendarPage';
import type { CalendarDay, Group } from '../types';

const apiMock = vi.hoisted(() => ({
  calendar: vi.fn(),
  groups: vi.fn(),
  setCalendarDay: vi.fn(),
  enableManualSession: vi.fn(),
}));

vi.mock('../api/client', () => ({ api: apiMock }));

const selectedDate = '2027-01-15';
const holiday: CalendarDay = {
  date: selectedDate,
  isNonWorking: true,
  note: 'Festivo futuro',
};

const group: Group = {
  id: 12,
  name: 'Grupo de tarde',
  level: 'Intermedio',
  modality: 'Mat',
  weekday: 2,
  startTime: '18:00',
  weeklySchedule: [{ weekday: 2, startTime: '18:00', durationMinutes: 60 }],
  recurrence: 'Semanal',
  classType: 'group',
  capacity: 8,
  studentIds: [],
  active: true,
};

describe('periodo del calendario', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.calendar.mockImplementation(async (start: string) => ({
      days: start === selectedDate ? [holiday] : [],
      sessions: [],
    }));
    apiMock.groups.mockResolvedValue([]);
    apiMock.setCalendarDay.mockResolvedValue(holiday);
    apiMock.enableManualSession.mockResolvedValue({});
  });

  it('muestra días no lectivos al seleccionar una fecha fuera del periodo inicial', async () => {
    render(<CalendarPage />);

    fireEvent.change(screen.getByLabelText('Fecha'), {
      target: { value: selectedDate },
    });

    expect(await screen.findByText('Festivo futuro')).toBeInTheDocument();
    await waitFor(() =>
      expect(apiMock.calendar).toHaveBeenLastCalledWith(
        selectedDate,
        '2027-02-25',
      ),
    );
  });

  it('marca una fecha no lectiva y conserva la nota introducida', async () => {
    const user = userEvent.setup();
    render(<CalendarPage />);
    const selectedDay = (screen.getByLabelText('Fecha') as HTMLInputElement)
      .value;
    await user.type(screen.getByLabelText(/Nota/), 'Cierre por festivo');

    await user.click(
      screen.getByRole('button', { name: 'Guardar día no lectivo' }),
    );

    await waitFor(() =>
      expect(apiMock.setCalendarDay).toHaveBeenCalledWith(
        selectedDay,
        true,
        'Cierre por festivo',
      ),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'El día quedó marcado como no lectivo.',
    );
  });

  it('habilita una sesión manual con la fecha elegida y el grupo cargado', async () => {
    const user = userEvent.setup();
    apiMock.groups.mockResolvedValue([group]);
    render(<CalendarPage />);
    await screen.findByRole('option', { name: /Grupo de tarde/ });
    const startsAt = '2027-01-16T18:15';
    fireEvent.change(screen.getByLabelText('Fecha y hora'), {
      target: { value: startsAt },
    });

    await user.click(screen.getByRole('button', { name: 'Habilitar sesión' }));

    await waitFor(() =>
      expect(apiMock.enableManualSession).toHaveBeenCalledWith(
        group.id,
        new Date(startsAt).toISOString(),
      ),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Se habilitó una sesión para el día no lectivo.',
    );
  });

  it('muestra un error comprensible cuando no se puede guardar un día', async () => {
    const user = userEvent.setup();
    apiMock.setCalendarDay.mockRejectedValueOnce(
      new Error('No se pudo guardar'),
    );
    render(<CalendarPage />);

    await user.click(
      screen.getByRole('button', { name: 'Guardar día no lectivo' }),
    );

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudo guardar',
    );
  });
});
