import { expect, test } from '@playwright/test';
import { TEST_NOW } from './clock';
import { bearerHeaders, E2E_USERS, signIn } from './auth-helper';

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(TEST_NOW));
});

test('la administradora descarga Excel y JSON y un alumno recibe 403', async ({
  page,
}) => {
  await signIn(page);
  const headers = await bearerHeaders(page);
  await page.getByRole('button', { name: 'Copias', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Copias de seguridad y exportación' }),
  ).toBeVisible();

  const excelDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar Excel (.xlsx)' }).click();
  const excel = await excelDownload;
  expect(excel.suggestedFilename()).toMatch(
    /^belen-pilates-export-\d{8}T\d{6}Z\.xlsx$/,
  );
  await expect(page.getByRole('status')).toContainText(
    excel.suggestedFilename(),
  );

  const jsonDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar copia JSON' }).click();
  const json = await jsonDownload;
  expect(json.suggestedFilename()).toMatch(
    /^belen-pilates-backup-v1-\d{8}T\d{6}Z\.json$/,
  );
  await expect(page.getByRole('status')).toContainText(
    json.suggestedFilename(),
  );

  for (const format of ['xlsx', 'json']) {
    const response = await page.request.get(`/api/exports/${format}`, {
      headers,
    });
    expect(response.status()).toBe(200);
    expect(response.headers()['content-disposition']).toContain(
      format === 'xlsx' ? '.xlsx' : '.json',
    );
  }

  await page.getByRole('button', { name: 'Abrir menú de usuario' }).click();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await signIn(page, E2E_USERS.student);
  for (const format of ['xlsx', 'json']) {
    const response = await page.request.get(`/api/exports/${format}`, {
      headers: await bearerHeaders(page),
    });
    expect(response.status()).toBe(403);
  }
});

test('la administradora corrige el perfil sin cambiar el identificador ni el teléfono', async ({
  page,
}) => {
  await signIn(page);
  const headers = await bearerHeaders(page);
  const phone = `+3467${Date.now().toString().slice(-7)}`;
  const createdResponse = await page.request.post('/api/students', {
    headers,
    data: {
      name: 'Alumna corrección e2e',
      phone,
      groupIds: [],
    },
  });
  expect(createdResponse.status()).toBe(201);
  const created = (await createdResponse.json()) as {
    id: number;
    phone: string;
  };

  await page.getByRole('button', { name: 'Ajustes', exact: true }).click();
  await page
    .getByRole('button', { name: 'Correcciones administrativas' })
    .click();
  const correctionPanel = page.getByRole('tabpanel', {
    name: 'Perfil del alumno',
  });
  await correctionPanel
    .getByRole('combobox', { name: 'Alumno', exact: true })
    .selectOption(String(created.id));
  await correctionPanel
    .getByLabel('Nombre', { exact: true })
    .fill('Alumna corregida e2e');
  await correctionPanel
    .getByLabel('Motivo de la corrección', { exact: true })
    .fill('Ajuste de ficha de prueba');
  await page
    .getByRole('button', { name: 'Guardar corrección de perfil' })
    .click();
  await expect(page.getByRole('status')).toContainText(
    'Datos del alumno corregidos.',
  );

  const updatedResponse = await page.request.get(
    `/api/students/${created.id}`,
    { headers },
  );
  expect(updatedResponse.status()).toBe(200);
  const updated = (await updatedResponse.json()) as {
    id: number;
    phone: string;
  };
  expect(updated).toEqual(
    expect.objectContaining({ id: created.id, phone: created.phone }),
  );
});
