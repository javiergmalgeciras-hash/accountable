import { describe, expect, it } from 'vitest';
import {
  normalizeOptionalPhone,
  normalizeStudentName,
  studentUpdatePayload,
  validateStudentName,
} from './students';
import type { Student } from '../types';

const records: Student[] = [
  {
    id: 12,
    name: 'María López',
    phone: '+34612345678',
    active: true,
    groupIds: [3, 8],
    hasAccount: false,
  },
];

describe('reglas visibles de alumnos', () => {
  it('limpia espacios del teléfono requerido', () => {
    expect(normalizeOptionalPhone('   ')).toBe('');
    expect(normalizeOptionalPhone(' +34 600 100 200 ')).toBe('+34 600 100 200');
  });

  it('rechaza nombres vacíos y permite nombres repetidos', () => {
    expect(validateStudentName('   ')).toBe(
      'El nombre del alumno es obligatorio.',
    );
    expect(normalizeStudentName('  MARÍA   LÓPEZ ')).toBe('maría lópez');
    expect(validateStudentName('  MARÍA   LÓPEZ ')).toBeNull();
  });

  it('permite editar su propio nombre sin cambiar el ID ni los grupos asignados', () => {
    const result = studentUpdatePayload(records[0], {
      name: 'María López García',
    });
    expect(result).toEqual({
      id: 12,
      name: 'María López García',
      phone: '+34612345678',
      groupIds: [3, 8],
    });
  });
});
