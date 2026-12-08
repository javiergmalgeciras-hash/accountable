import { request } from './client';

export type CreateStudentAccountInput = {
  email: string;
  initialPassword: string;
};

export type CreatedStudentAccount = {
  accountId: string;
  studentId: number;
  email: string;
};

export const accountsApi = {
  createStudentAccount: (studentId: number, body: CreateStudentAccountInput) =>
    request<CreatedStudentAccount>(`/students/${studentId}/account`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
};
