import type { Group, GroupInput } from '../types';
import { request } from './client';

export type CorrectionAbsence = {
  id: number;
  studentId: number;
  studentName: string;
  sessionId: number;
  sessionStartsAt: string;
  durationMinutes: number | null;
  classType: 'individual' | 'group';
  groupName: string;
  entitlementStatus: 'available' | 'expired';
  deadline: string;
};

export type CorrectionRecovery = {
  id: number;
  absenceId: number;
  studentId: number;
  studentName: string;
  sessionId: number;
  sessionStartsAt: string;
  durationMinutes: number | null;
  classType: 'individual' | 'group';
  groupName: string;
  originStartsAt: string;
  originDurationMinutes: number | null;
  originClassType: 'individual' | 'group';
  deadline: string;
};

export type AdminCorrectionRecords = {
  absences: CorrectionAbsence[];
  recoveries: CorrectionRecovery[];
};

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

export const adminApi = {
  correctionRecords: () =>
    request<AdminCorrectionRecords>('/admin/correction-records'),
  correctStudentProfile: (
    studentId: number,
    body: { name: string; phone: string; reason: string },
  ) =>
    request<{ id: number; name: string; phone: string }>(
      `/admin/students/${studentId}/profile`,
      json('PUT', body),
    ),
  correctGroup: (groupId: number, body: GroupInput & { reason: string }) =>
    request<Group>(`/admin/groups/${groupId}`, json('PUT', body)),
  revokeAbsence: (
    absenceId: number,
    body: { reason: string; replacementSessionId?: number },
  ) => request(`/corrections/absences/${absenceId}/revoke`, json('POST', body)),
  moveRecovery: (
    recoveryId: number,
    body: { sessionId: number; reason: string },
  ) =>
    request(`/corrections/recoveries/${recoveryId}/move`, json('POST', body)),
};
