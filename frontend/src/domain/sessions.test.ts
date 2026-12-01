import { describe, expect, it } from 'vitest';
import { availabilityLabel, occupancyLabel, sessionState } from './sessions';

describe('estado y ocupaciÃ³n de una sesiÃ³n', () => {
  it('prioriza la clase completa aunque haya cambios registrados', () => {
    expect(
      sessionState({
        freeSeats: 0,
        absences: [{ id: 1, studentId: 2, name: 'Ana' }],
        recoveries: [{ id: 3, studentId: 4, name: 'Eva' }],
      }),
    ).toBe('complete');
  });

  it('distingue sesiones con ausencia, recuperación o sin cambios', () => {
    expect(
      sessionState({
        freeSeats: 1,
        absences: [{ id: 1, studentId: 2, name: 'Ana' }],
        recoveries: [{ id: 3, studentId: 4, name: 'Eva' }],
      }),
    ).toBe('absence');
    expect(
      sessionState({
        freeSeats: 2,
        absences: [],
        recoveries: [{ id: 3, studentId: 4, name: 'Eva' }],
      }),
    ).toBe('recovery');
    expect(sessionState({ freeSeats: 2, absences: [], recoveries: [] })).toBe(
      'available',
    );
  });

  it('comunica plazas libres con el singular, el plural y el estado completo', () => {
    expect(availabilityLabel({ freeSeats: 0 })).toBe('Completa');
    expect(availabilityLabel({ freeSeats: 1 })).toBe('1 plaza libre');
    expect(availabilityLabel({ freeSeats: 3 })).toBe('3 plazas libres');
    expect(occupancyLabel({ occupancy: 7, capacity: 8, freeSeats: 1 })).toBe(
      '7 de 8 ocupadas · 1 plaza libre',
    );
  });
});
