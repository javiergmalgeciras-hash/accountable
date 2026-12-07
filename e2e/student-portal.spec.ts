import { expect, test } from '@playwright/test';
import { TEST_NOW } from './clock';
import { bearerHeaders, E2E_USERS, signIn } from './auth-helper';

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(TEST_NOW));
  await signIn(page, E2E_USERS.student);
});

test('el alumno ve su portal y la respuesta omite datos personales de terceros', async ({
  page,
}) => {
  await expect(page.getByRole('heading', { name: 'Hola, Alumna de prueba 01' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Tus clases' })).toBeVisible();
  const response = await page.request.get('/api/portal', {
    headers: await bearerHeaders(page),
  });
  expect(response.status()).toBe(200);
  const body = await response.text();
  expect(body).toContain('Alumna de prueba 01');
  expect(body).not.toContain('Alumna de prueba 02');
  expect(body).not.toContain('phone');

  const adminOnly = await page.request.get('/api/admin/search?q=Alumna', {
    headers: await bearerHeaders(page),
  });
  expect(adminOnly.status()).toBe(403);
});
