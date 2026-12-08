import { request } from './client';
import type { PilatesSession } from '../types';

export function eligibleAbsenceSessions(
  studentId: number,
): Promise<PilatesSession[]> {
  return request<PilatesSession[]>(
    `/sessions/quick-absence?student_id=${encodeURIComponent(studentId)}`,
  );
}
