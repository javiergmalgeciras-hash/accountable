import type {
  AbsenceRecord,
  CalendarDay,
  Group,
  GroupInput,
  PilatesSession,
  RecoveryOption,
  Student,
} from '../types';
import { getAccessToken } from '../auth/session';

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api${path}`, {
    ...init,
    headers,
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(payload?.detail ?? 'No se pudo completar la operación.');
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

export const api = {
  students: (q = '') =>
    request<Student[]>(`/students${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  studentSessions: (studentId: number) =>
    request<PilatesSession[]>(`/students/${studentId}/sessions`),
  createStudent: (body: { name: string; phone: string; groupIds: number[] }) =>
    request<Student>('/students', json('POST', body)),
  updateStudent: (
    id: number,
    body: { name: string; phone: string; groupIds: number[]; reason: string },
  ) => request<Student>(`/students/${id}`, json('PUT', body)),
  deactivateStudent: (id: number, body: { reason: string }) =>
    request<void>(`/students/${id}`, json('DELETE', body)),
  groups: (q = '') =>
    request<Group[]>(`/groups${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  adminSearch: (q: string) =>
    request<{ students: Student[]; groups: Group[] }>(
      `/admin/search?q=${encodeURIComponent(q)}`,
    ),
  signOut: () => request<void>('/auth/sign-out', { method: 'POST' }),
  authSession: () =>
    request<{
      authenticated: true;
      role: 'administrator' | 'student';
      studentId: number | null;
      mustChangePassword: boolean;
      email: string;
    }>('/auth/session'),
  changeInitialPassword: (password: string) =>
    request<{ mustChangePassword: false }>(
      '/auth/change-initial-password',
      json('POST', { password }),
    ),
  recoveryPolicy: () =>
    request<{ noticeHours: number; recoveryDays: number; updatedAt: string }>(
      '/recovery-policy',
    ),
  updateRecoveryPolicy: (body: {
    noticeHours: number;
    recoveryDays: number;
    reason: string;
  }) =>
    request<{ noticeHours: number; recoveryDays: number; updatedAt: string }>(
      '/recovery-policy',
      json('PUT', body),
    ),
  createGroup: (body: GroupInput) =>
    request<Group>('/groups', json('POST', body)),
  updateGroup: (id: number, body: GroupInput & { reason: string }) =>
    request<Group>(`/groups/${id}`, json('PUT', body)),
  sessions: (start: string, end = start, groupId?: number) =>
    request<PilatesSession[]>(
      `/sessions?start=${start}&end=${end}${groupId ? `&group_id=${groupId}` : ''}`,
    ),
  session: (id: number) => request<PilatesSession>(`/sessions/${id}`),
  absences: () => request<AbsenceRecord[]>('/absences'),
  registerAbsence: (studentId: number, sessionId: number) =>
    request('/absences', json('POST', { studentId, sessionId })),
  recoveryOptions: (absenceId: number) =>
    request<RecoveryOption[]>(`/absences/${absenceId}/recoveries`),
  bookRecovery: (absenceId: number, sessionId: number) =>
    request('/recoveries', json('POST', { absenceId, sessionId })),
  calendar: (start: string, end: string) =>
    request<{ days: CalendarDay[]; sessions: PilatesSession[] }>(
      `/calendar?start=${start}&end=${end}`,
    ),
  setCalendarDay: (day: string, isNonWorking: boolean, note: string | null) =>
    request<CalendarDay>(
      `/calendar/days/${day}`,
      json('PUT', { isNonWorking, note }),
    ),
  enableManualSession: (groupId: number, startsAt: string) =>
    request<PilatesSession>(
      '/calendar/manual-sessions',
      json('POST', { groupId, startsAt }),
    ),
};
