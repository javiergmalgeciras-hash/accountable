import type { AbsenceRecord, RecoveryOption } from '../types';
import { request } from './client';

type RegisteredAbsence = {
  id: number;
  studentId: number;
  sessionId: number;
  registeredAt: string;
  entitlementId: number;
  deadline: string;
};

type ConfirmedRecovery = {
  id: number;
  absenceId: number;
  entitlementId: number;
  sessionId: number;
  confirmedAt: string;
  status: 'confirmed';
};

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

export const bookingsApi = {
  absences: () => request<AbsenceRecord[]>('/absences'),
  registerAbsence: (studentId: number, sessionId: number) =>
    request<RegisteredAbsence>(
      '/absences',
      json('POST', { studentId, sessionId }),
    ),
  recoveryOptions: (absenceId: number) =>
    request<RecoveryOption[]>(`/absences/${absenceId}/recoveries`),
  bookRecovery: (absenceId: number, sessionId: number) =>
    request<ConfirmedRecovery>(
      '/recoveries',
      json('POST', { absenceId, sessionId }),
    ),
};
