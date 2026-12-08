import { expect, test } from '@playwright/test';
import { TEST_NOW } from './clock';
import { bearerHeaders, E2E_USERS, signIn } from './auth-helper';

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function addDays(date: Date, days: number): Date {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}

function sessionLabel(value: string): string {
  return new Intl.DateTimeFormat('es-ES', {
    timeZone: 'Europe/Madrid',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(TEST_NOW));
});

test('el alumno ve su portal y la respuesta omite datos personales de terceros', async ({
  page,
}) => {
  await signIn(page, E2E_USERS.student);
  await expect(
    page.getByRole('heading', { name: 'Hola, Alumna de prueba 01' }),
  ).toBeVisible();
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

test('el alumno comunica una ausencia y reserva una recuperaciÃ³n desde su portal', async ({
  page,
}) => {
  await signIn(page, E2E_USERS.student);
  const portalResponse = await page.request.get('/api/portal', {
    headers: await bearerHeaders(page),
  });
  expect(portalResponse.status()).toBe(200);
  const portal = (await portalResponse.json()) as {
    sessions: {
      id: number;
      startsAt: string;
      absenceId: number | null;
      group: { name: string };
    }[];
  };
  const nextWeek = dayKey(addDays(new Date(TEST_NOW), 7));
  const origin = portal.sessions.find(
    (session) =>
      session.group.name === 'Reformer mañana' &&
      session.startsAt.startsWith(nextWeek) &&
      session.startsAt.includes('T08:00:00') &&
      session.absenceId === null,
  );
  expect(origin).toBeTruthy();

  const label = sessionLabel(origin!.startsAt);
  const originCard = page
    .locator('.portal-session')
    .filter({ hasText: origin!.group.name })
    .filter({ hasText: label });
  await expect(originCard).toBeVisible();
  const absenceResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/portal/absences') &&
      response.request().method() === 'POST',
  );
  await originCard.getByRole('button', { name: 'Avisar ausencia' }).click();
  const createdAbsence = await absenceResponse;
  expect(createdAbsence.status()).toBe(201);
  await expect(page.getByRole('status')).toContainText(
    'La ausencia quedó registrada.',
  );

  const absenceCard = page
    .locator('.portal-absence')
    .filter({ hasText: origin!.group.name })
    .filter({ hasText: label });
  await expect(absenceCard).toBeVisible();
  await absenceCard
    .getByRole('button', { name: 'Buscar recuperación' })
    .click();
  const recoveryOption = page
    .locator('.portal-recovery-option')
    .filter({ hasText: 'Reformer inicial tarde' })
    .first();
  await expect(recoveryOption).toBeVisible();
  await recoveryOption.getByRole('button', { name: 'Elegir sesión' }).click();
  const confirmation = page.getByRole('dialog', {
    name: 'Confirmar recuperación',
  });
  await expect(confirmation).toContainText(origin!.group.name);
  await expect(confirmation).toContainText('Reformer inicial tarde');
  await expect(
    confirmation.getByRole('button', { name: 'Confirmar reserva' }),
  ).toBeVisible();
  await confirmation.getByRole('button', { name: 'Confirmar reserva' }).click();
  await expect(page.getByRole('status')).toContainText(
    'La clase de recuperación quedó reservada.',
  );
  await expect(absenceCard).toContainText('Recuperación confirmada');
  await expect(
    absenceCard.getByRole('button', { name: /cancelar|anular/i }),
  ).toHaveCount(0);
});

test('dos alumnos sintéticos solo ven su portal y no pueden consultar derechos ajenos', async ({
  page,
}) => {
  const email = `alumna-dos-${Date.now()}@example.test`;
  const initialPassword = 'Inicio-sintetico-23!';
  const studentName = `Alumna privacidad ${Date.now()}`;
  const groupName = `Grupo privado ${Date.now()}`;
  const classDay = dayKey(addDays(new Date(TEST_NOW), 3));

  await signIn(page);
  const adminHeaders = await bearerHeaders(page);
  const createdStudent = await page.request.post('/api/students', {
    headers: adminHeaders,
    data: {
      name: studentName,
      phone: `+3468${Date.now().toString().slice(-7)}`,
      groupIds: [],
    },
  });
  expect(createdStudent.status()).toBe(201);
  const student = (await createdStudent.json()) as { id: number };
  const createdAccount = await page.request.post(
    `/api/students/${student.id}/account`,
    {
      headers: adminHeaders,
      data: { email, initialPassword },
    },
  );
  expect(createdAccount.status()).toBe(201);
  const createdGroup = await page.request.post('/api/groups', {
    headers: adminHeaders,
    data: {
      name: groupName,
      level: 'Inicial',
      modality: 'Reformer',
      weeklySchedule: [{ weekday: 4, startTime: '15:00', durationMinutes: 60 }],
      recurrence: 'Puntual',
      oneOffDate: classDay,
      classType: 'group',
      capacity: 4,
      studentIds: [student.id],
    },
  });
  expect(createdGroup.status()).toBe(201);
  const group = (await createdGroup.json()) as { id: number };
  const sessionsResponse = await page.request.get(
    `/api/sessions?start=${classDay}&end=${classDay}&group_id=${group.id}`,
    { headers: adminHeaders },
  );
  expect(sessionsResponse.status()).toBe(200);
  const sessions = (await sessionsResponse.json()) as { id: number }[];
  expect(sessions).toHaveLength(1);
  const absenceResponse = await page.request.post('/api/absences', {
    headers: adminHeaders,
    data: { studentId: student.id, sessionId: sessions[0].id },
  });
  expect(absenceResponse.status()).toBe(201);
  const otherAbsence = (await absenceResponse.json()) as { id: number };

  await page.getByRole('button', { name: 'Abrir menú de usuario' }).click();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await signIn(page, E2E_USERS.student);
  const firstPortal = await page.request.get('/api/portal', {
    headers: await bearerHeaders(page),
  });
  expect(firstPortal.status()).toBe(200);
  const firstBody = await firstPortal.text();
  expect(firstBody).toContain('Alumna de prueba 01');
  expect(firstBody).not.toContain(studentName);
  expect(firstBody).not.toContain(groupName);
  const privateAbsence = await page.request.get(
    `/api/portal/absences/${otherAbsence.id}/recoveries`,
    { headers: await bearerHeaders(page) },
  );
  expect(privateAbsence.status()).toBe(404);

  await page.getByRole('button', { name: 'Abrir menú de usuario' }).click();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await page.goto('/');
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
    page.getByRole('heading', { name: `Hola, ${studentName}` }),
  ).toBeVisible();
  const secondPortal = await page.request.get('/api/portal', {
    headers: await bearerHeaders(page),
  });
  expect(secondPortal.status()).toBe(200);
  const secondBody = await secondPortal.text();
  expect(secondBody).toContain(studentName);
  expect(secondBody).not.toContain('Alumna de prueba 01');
  expect(secondBody).toContain(groupName);
});
