import { describe, expect, it, vi } from 'vitest';
import {
  centerWeekday,
  dateKey,
  formatDateTime,
  parseCenterDateTime,
} from './dates';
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

  it.each(['UTC', 'Europe/Madrid'])(
    'formatea horas locales del centro con TZ del host=%s',
    (hostTimeZone) => {
      vi.stubEnv('TZ', hostTimeZone);
      try {
        expect(formatDateTime('2026-11-18T09:30:00')).toContain('09:30');
        expect(parseCenterDateTime('2026-11-18T09:30:00').toISOString()).toBe(
          '2026-11-18T08:30:00.000Z',
        );
      } finally {
        vi.unstubAllEnvs();
      }
    },
  );
});
