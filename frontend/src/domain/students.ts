import type { Student } from '../types';

export function normalizeStudentName(name: string): string {
  return name.trim().replace(/\s+/g, ' ').toLowerCase();
}

export function normalizeOptionalPhone(
  phone: string | null | undefined,
): string {
  return phone?.trim() ?? '';
}

export function validateStudentName(name: string): string | null {
  if (!normalizeStudentName(name))
    return 'El nombre del alumno es obligatorio.';
  return null;
}

export function studentUpdatePayload(
  student: Student,
  changes: Partial<Pick<Student, 'name' | 'phone' | 'groupIds'>>,
) {
  return {
    id: student.id,
    name: changes.name ?? student.name,
    phone: changes.phone ?? student.phone,
    groupIds: changes.groupIds ?? [...student.groupIds],
  };
}
