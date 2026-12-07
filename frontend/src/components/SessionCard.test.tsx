import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SessionCard } from './SessionCard';
import type { PilatesSession } from '../types';

const apiMock = vi.hoisted(() => ({ registerAbsence: vi.fn() }));
vi.mock('../api/client', () => ({ api: apiMock }));

const session: PilatesSession = {
  id: 5,
  startsAt: '2026-11-18T09:30:00',
  capacity: 8,
  occupancy: 6,
  freeSeats: 2,
  status: 'Disponible',
  classType: 'group',
  enabled: true,
  manual: false,
  group: {
    id: 3,
    name: 'Grupo mañana',
    level: 'Inicial',
    modality: 'Reformer',
  },
  students: [{ id: 9, name: 'Alumna ficticia', phone: null, absent: false }],
  absences: [{ id: 2, studentId: 10, name: 'Otra alumna' }],
  recoveries: [{ id: 4, studentId: 11, name: 'Recuperación ficticia' }],
  labels: ['Ausencia', 'Recuperación'],
};

describe('tarjeta de sesión', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.registerAbsence.mockResolvedValue({});
  });

  it('muestra horario, grupo, nivel, modalidad y ocupación en texto', () => {
    render(<SessionCard session={session} onChanged={vi.fn()} />);
    expect(screen.getByText('09:30')).toBeInTheDocument();
    expect(screen.getByText('Reformer · Inicial')).toBeInTheDocument();
    expect(
      screen.getByText('Grupo mañana · 1 alumno asignado'),
    ).toBeInTheDocument();
    expect(screen.getByText('6 de 8')).toBeInTheDocument();
    expect(screen.getAllByText('2 plazas libres')).toHaveLength(1);
  });

  it.each(['UTC', 'Europe/Madrid'])(
    'muestra la hora de Europe/Madrid con TZ del host=%s',
    (hostTimeZone) => {
      vi.stubEnv('TZ', hostTimeZone);
      try {
        const { container, unmount } = render(
          <SessionCard session={session} onChanged={vi.fn()} />,
        );
        expect(container.querySelector('time')).toHaveTextContent('09:30');
        unmount();
      } finally {
        vi.unstubAllEnvs();
      }
    },
  );

  it('distingue las ausencias y las recuperaciones y permite consultar participantes', () => {
    render(<SessionCard session={session} onChanged={vi.fn()} />);
    expect(screen.getByText('1 ausencia')).toBeInTheDocument();
    expect(screen.getByText('1 recuperación')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Reformer · Inicial/ }));
    expect(screen.getByText('Alumna ficticia')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Registrar ausencia' }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Registrar ausencia' }));
    expect(screen.getByRole('dialog')).toHaveTextContent('Confirmar ausencia');
    expect(screen.getByRole('dialog')).toHaveTextContent('Alumna ficticia');
  });

  it('registra una ausencia tras confirmar y actualiza la agenda', async () => {
    const onChanged = vi.fn();
    render(<SessionCard session={session} onChanged={onChanged} />);
    fireEvent.click(screen.getByRole('button', { name: /Reformer · Inicial/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Registrar ausencia' }));
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar ausencia' }));

    await waitFor(() =>
      expect(apiMock.registerAbsence).toHaveBeenCalledWith(9, session.id),
    );
    expect(onChanged).toHaveBeenCalledOnce();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('muestra el error de API cuando se rechaza una ausencia', async () => {
    apiMock.registerAbsence.mockRejectedValueOnce(
      new Error('Preaviso insuficiente'),
    );
    render(<SessionCard session={session} onChanged={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: /Reformer · Inicial/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Registrar ausencia' }));
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar ausencia' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Preaviso insuficiente',
    );
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
