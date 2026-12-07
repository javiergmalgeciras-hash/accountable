import { describe, expect, it } from 'vitest';
import { centerWeekday, dateKey, formatDateTime } from './dates';
import { formatSessionInterval } from './schedules';

describe('fechas de la zona del centro', () => {
  it('calcula el día de agenda en Europe/Madrid aunque el navegador use UTC', () => {
    const instant = new Date('2026-11-17T23:30:00Z');

    expect(dateKey(instant)).toBe('2026-11-18');
    expect(centerWeekday(instant)).toBe(3);
    expect(formatDateTime('2026-11-17T23:30:00Z')).toContain('miércoles, 18');
  });

  it('presenta el salto horario de marzo en la hora local del centro', () => {
    expect(formatSessionInterval('2026-03-29T00:30:00Z', 60)).toBe(
      '01:30–03:30',
    );
  });
});
