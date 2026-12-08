export type StudentPortalSession = {
  id: number;
  startsAt: string;
  durationMinutes: number | null;
  classType: 'individual' | 'group';
  capacity: number;
  reservedPlaces: number;
  freeSeats: number;
  absenceId: number | null;
  recoveryId: number | null;
  group: { id: number; name: string; level: string; modality: string };
};

export type StudentPortalData = {
  student: { id: number; name: string };
  period: { start: string; end: string };
  sessions: StudentPortalSession[];
  absences: {
    id: number;
    sessionId: number;
    registeredAt: string;
    sessionStartsAt: string;
    groupName: string;
    deadline: string;
  }[];
  recoveries: {
    id: number;
    absenceId: number;
    sessionId: number;
    confirmedAt: string;
    status: string;
  }[];
};

export type PortalRecoveryOption = {
  id: number;
  startsAt: string;
  durationMinutes: number | null;
  freeSeats: number;
  group: { name: string; level: string; modality: string };
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init?.headers as Record<string, string> | undefined),
  };
  const token = getAccessToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api/portal${path}`, {
    ...init,
    headers,
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(body?.detail ?? 'No se pudo completar la operación.');
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const portalApi = {
  get: () => request<StudentPortalData>(''),
  reportAbsence: (sessionId: number) =>
    request('/absences', {
      method: 'POST',
      body: JSON.stringify({ sessionId }),
    }),
  recoveryOptions: (absenceId: number) =>
    request<PortalRecoveryOption[]>(`/absences/${absenceId}/recoveries`),
  bookRecovery: (absenceId: number, sessionId: number) =>
    request('/recoveries', {
      method: 'POST',
      body: JSON.stringify({ absenceId, sessionId }),
    }),
};
import { getAccessToken } from '../auth/session';
