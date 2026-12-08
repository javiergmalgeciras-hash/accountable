import { request } from './client';

export type RecoveryPolicy = {
  noticeHours: number;
  recoveryDays: number;
  updatedAt: string;
};

export type RecoveryPolicyUpdate = {
  noticeHours: number;
  recoveryDays: number;
  reason: string;
};

export const policyApi = {
  recoveryPolicy: () => request<RecoveryPolicy>('/recovery-policy'),
  updateRecoveryPolicy: (body: RecoveryPolicyUpdate) =>
    request<RecoveryPolicy>('/recovery-policy', {
      method: 'PUT',
      body: JSON.stringify(body),
    }),
};
