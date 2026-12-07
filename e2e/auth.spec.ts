import { expect, test } from '@playwright/test';
import { TEST_NOW } from './clock';
import { bearerHeaders, E2E_USERS, signIn } from './auth-helper';

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(TEST_NOW));
});

test('una visitante solo recibe el acceso y la API deniega llamadas directas', async ({
  page,
}) => {
  await page.goto('/');
  await expect(
    page.getByRole('heading', { name: 'Iniciar sesión' }),
  ).toBeVisible();
  const response = await page.request.get('/api/students');
  expect(response.status()).toBe(401);
  await expect(page.getByRole('button', { name: 'Alumnos' })).toHaveCount(0);
});

test('una administradora entra, conserva el rol del servidor y puede cerrar sesión', async ({
  page,
}) => {
  await signIn(page);
  await expect(
    page.getByRole('button', { name: 'Abrir menú de usuario' }),
  ).toBeVisible();
  const sessionResponse = await page.request.get('/api/auth/session', {
    headers: await bearerHeaders(page),
  });
  expect(sessionResponse.status()).toBe(200);
  expect(await sessionResponse.json()).toMatchObject({
    role: 'administrator',
    mustChangePassword: false,
  });

  const searchResponse = await page.request.get('/api/admin/search?q=Alumna', {
    headers: await bearerHeaders(page),
  });
  expect(searchResponse.status()).toBe(200);

  await page.getByRole('button', { name: 'Abrir menú de usuario' }).click();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await expect(
    page.getByRole('heading', { name: 'Iniciar sesión' }),
  ).toBeVisible();
});

test('el primer acceso no puede saltar el cambio de contraseña llamando a la API', async ({
  page,
}) => {
  await signIn(page, E2E_USERS.pendingStudent);
  await expect(
    page.getByRole('heading', { name: 'Cambia la contraseña inicial' }),
  ).toBeVisible();
  const response = await page.request.get('/api/portal', {
    headers: await bearerHeaders(page),
  });
  expect(response.status()).toBe(403);

  await page.getByLabel('Nueva contraseña').fill('clave-nueva-e2e');
  await page.getByLabel('Repite la contraseña').fill('clave-nueva-e2e');
  await page.getByRole('button', { name: 'Cambiar contraseña' }).click();
  await expect(page.getByRole('heading', { name: /Hola,/ })).toBeVisible();
});
