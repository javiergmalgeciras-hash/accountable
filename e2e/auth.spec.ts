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

test('la administradora renueva y valida la sesión tras cambiar la contraseña inicial', async ({
  page,
}) => {
  await signIn(page, E2E_USERS.pendingAdministrator);
  await page.getByLabel('Nueva contraseña').fill('Clave-admin-renovada-42!');
  await page.getByLabel('Repite la contraseña').fill('Clave-admin-renovada-42!');
  await page.getByRole('button', { name: 'Cambiar contraseña' }).click();

  await expect(
    page.getByRole('navigation', { name: 'Navegación principal' }),
  ).toBeVisible();
  const headers = await bearerHeaders(page);
  const sessionResponse = await page.request.get('/api/auth/session', {
    headers,
  });
  expect(sessionResponse.status()).toBe(200);
  expect(await sessionResponse.json()).toMatchObject({
    role: 'administrator',
    mustChangePassword: false,
  });

  await page.getByRole('button', { name: 'Alumnos', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Alumnos', exact: true }),
  ).toBeVisible();
  const studentsResponse = await page.request.get('/api/students', { headers });
  expect(studentsResponse.status()).toBe(200);
});

test('la administradora crea una cuenta y el alumno completa el cambio inicial', async ({
  page,
}) => {
  const name = 'Alumna E2E Cuenta';
  const email = `alumna-${Date.now()}@example.test`;
  const initialPassword = 'Inicio-sintetico-23!';
  await signIn(page);
  await page.getByRole('button', { name: 'Alumnos', exact: true }).click();
  await page.getByLabel('Nombre', { exact: true }).fill(name);
  await page.getByLabel('Teléfono', { exact: true }).fill('+34677712345');
  await page.getByRole('button', { name: 'Crear alumno' }).click();

  const student = page.locator('.student-item').filter({ hasText: name });
  await expect(student).toContainText('Sin cuenta de acceso');
  await student.getByRole('button', { name: 'Crear acceso' }).click();
  await page.getByLabel('Correo electrónico').fill(email);
  await page.getByLabel('Contraseña inicial').fill(initialPassword);
  await page.getByRole('button', { name: 'Crear cuenta de acceso' }).click();
  await expect(page.getByRole('status')).toContainText(
    'Comunica las credenciales por un medio privado',
  );
  await expect(student).toContainText('Cuenta de acceso creada');
  await expect(
    student.getByRole('button', { name: 'Crear acceso' }),
  ).toHaveCount(0);

  await page.getByRole('button', { name: 'Abrir menú de usuario' }).click();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await page.getByLabel('Correo electrónico').fill(email);
  await page.getByLabel('Contraseña').fill(initialPassword);
  await page.getByRole('button', { name: 'Entrar' }).click();
  await expect(
    page.getByRole('heading', { name: 'Cambia la contraseña inicial' }),
  ).toBeVisible();

  await page.getByLabel('Nueva contraseña').fill('Actualizada-e2e-42!');
  await page.getByLabel('Repite la contraseña').fill('Actualizada-e2e-42!');
  await page.getByRole('button', { name: 'Cambiar contraseña' }).click();
  await expect(
    page.getByRole('heading', { name: `Hola, ${name}` }),
  ).toBeVisible();
});
