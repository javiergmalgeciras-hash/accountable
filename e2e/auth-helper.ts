import { expect, type Page } from '@playwright/test';

export const E2E_USERS = {
  administrator: {
    email: 'admin@example.test',
    password: 'admin-test-password',
  },
  student: {
    email: 'student@example.test',
    password: 'student-test-password',
  },
  pendingStudent: {
    email: 'pending@example.test',
    password: 'pending-test-password',
  },
  pendingAdministrator: {
    email: 'pending-admin@example.test',
    password: 'pending-admin-test-password',
  },
};

export async function signIn(
  page: Page,
  credentials = E2E_USERS.administrator,
): Promise<void> {
  await page.goto('/');
  await page.getByLabel('Correo electrónico').fill(credentials.email);
  await page.getByLabel('Contraseña').fill(credentials.password);
  await page.getByRole('button', { name: 'Entrar' }).click();
  if (credentials.email === E2E_USERS.administrator.email) {
    await expect(
      page.getByRole('navigation', { name: 'Navegación principal' }),
    ).toBeVisible();
  } else if (
    credentials.email === E2E_USERS.pendingStudent.email ||
    credentials.email === E2E_USERS.pendingAdministrator.email
  ) {
    await expect(
      page.getByRole('heading', { name: 'Cambia la contraseña inicial' }),
    ).toBeVisible();
  } else {
    await expect(page.getByRole('heading', { name: /Hola,/ })).toBeVisible();
  }
}

export async function bearerHeaders(
  page: Page,
): Promise<Record<string, string>> {
  const token = await page.evaluate(() => {
    const raw = sessionStorage.getItem('belen-pilates-auth-session');
    return raw
      ? (JSON.parse(raw) as { access_token: string }).access_token
      : '';
  });
  return token ? { Authorization: `Bearer ${token}` } : {};
}
