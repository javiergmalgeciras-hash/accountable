import { expect, test } from '@playwright/test';
import type { Locator } from '@playwright/test';
import { TEST_NOW } from './clock';
import { bearerHeaders, signIn } from './auth-helper';

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date(TEST_NOW));
  await signIn(page);
});

function testToday(): Date {
  return new Date(TEST_NOW);
}

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function addDays(date: Date, days: number): Date {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}

function luminance(color: string): number {
  const channels = color
    .match(/[\d.]+/g)
    ?.slice(0, 3)
    .map(Number);
  if (!channels || channels.length !== 3) {
    throw new Error(`No se pudo interpretar el color CSS: ${color}`);
  }

  const [red, green, blue] = channels.map((channel) => {
    const normalized = channel / 255;
    return normalized <= 0.04045
      ? normalized / 12.92
      : ((normalized + 0.055) / 1.055) ** 2.4;
  });
  return red * 0.2126 + green * 0.7152 + blue * 0.0722;
}

function contrastRatio(foreground: string, background: string): number {
  const foregroundLuminance = luminance(foreground);
  const backgroundLuminance = luminance(background);
  return (
    (Math.max(foregroundLuminance, backgroundLuminance) + 0.05) /
    (Math.min(foregroundLuminance, backgroundLuminance) + 0.05)
  );
}

async function expectTextContrast(locator: Locator): Promise<void> {
  const ratio = await locator.evaluate((element) => {
    const styles = window.getComputedStyle(element);
    return { foreground: styles.color, background: styles.backgroundColor };
  });

  expect(
    contrastRatio(ratio.foreground, ratio.background),
  ).toBeGreaterThanOrEqual(4.5);
}

test('modo oscuro se alterna, persiste tras recargar y captura Agenda en ambos modos', async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.evaluate(() =>
    localStorage.setItem('belen-pilates-theme', 'light'),
  );
  await page.goto('/');

  const root = page.locator('html');
  const userMenu = page.getByRole('button', { name: 'Abrir menú de usuario' });
  await expect(root).toHaveAttribute('data-theme', 'light');
  await expect(
    page.getByRole('heading', { name: 'Sesiones de hoy' }),
  ).toBeVisible();
  await expect(page.getByText('08:00').first()).toBeVisible();
  await page.screenshot({
    path: 'docs/changes/dark-mode/agenda-light.png',
    fullPage: true,
  });

  await userMenu.click();
  await page.getByRole('radio', { name: 'Oscuro' }).click();
  await expect(root).toHaveAttribute('data-theme', 'dark');

  const navigation = page.getByRole('navigation', {
    name: 'Navegación principal',
  });
  for (const label of [
    'Alumnos',
    'Grupos y horarios',
    'Ausencias y recuperaciones',
    'Calendario del centro',
    'Agenda',
  ]) {
    await navigation.getByRole('button', { name: label }).click();
    await expect(userMenu).toBeVisible();
    await expect(root).toHaveAttribute('data-theme', 'dark');
  }

  await page.reload();
  await expect(root).toHaveAttribute('data-theme', 'dark');
  await expect(
    page.getByRole('heading', { name: 'Sesiones de hoy' }),
  ).toBeVisible();
  await expect(page.getByText('08:00').first()).toBeVisible();
  await page.screenshot({
    path: 'docs/changes/dark-mode/agenda-dark.png',
    fullPage: true,
  });

  await navigation.getByRole('button', { name: 'Alumnos' }).click();
  const activeNavigationItem = navigation.getByRole('button', {
    name: 'Alumnos',
  });
  await activeNavigationItem.hover();
  await expectTextContrast(activeNavigationItem);

  await page.keyboard.press('Tab');
  const focusColors = await page.evaluate(() => {
    const focused = document.activeElement;
    if (!focused) throw new Error('No hay un control enfocado.');
    return {
      outlineStyle: getComputedStyle(focused).outlineStyle,
      outlineColor: getComputedStyle(focused).outlineColor,
      surfaceColor: getComputedStyle(document.querySelector('.sidebar')!)
        .backgroundColor,
    };
  });
  expect(focusColors.outlineStyle).toBe('solid');
  expect(
    contrastRatio(focusColors.outlineColor, focusColors.surfaceColor),
  ).toBeGreaterThanOrEqual(3);

  const primaryButton = page.getByRole('button', { name: 'Crear alumno' });
  await expectTextContrast(primaryButton);
  await primaryButton.hover();
  await expectTextContrast(primaryButton);
  await expect
    .poll(() =>
      primaryButton.evaluate(
        (button) => getComputedStyle(button).backgroundColor,
      ),
    )
    .toBe('rgb(41, 81, 120)');

  await userMenu.hover();
  await expectTextContrast(userMenu);
  const student = page.locator('.student-item').first();
  await student.getByRole('button', { name: 'Editar' }).click();
  const secondaryButton = page.getByRole('button', {
    name: 'Cancelar',
    exact: true,
  });
  await secondaryButton.hover();
  await expectTextContrast(secondaryButton);
  await secondaryButton.click();

  await userMenu.click();
  await page.getByRole('radio', { name: 'Claro' }).click();
  await expect(root).toHaveAttribute('data-theme', 'light');
  await primaryButton.hover();
  await expectTextContrast(primaryButton);
  await expect
    .poll(() =>
      primaryButton.evaluate(
        (button) => getComputedStyle(button).backgroundColor,
      ),
    )
    .toBe('rgb(41, 81, 120)');
});

test('agenda cambia entre vistas de día y semana y comunica ocupación', async ({
  page,
}) => {
  await page.goto('/');
  await expect(
    page.getByRole('heading', { name: 'Agenda', level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole('heading', { name: 'Sesiones de hoy' }),
  ).toBeVisible();
  await expect(page.getByText('08:00').first()).toBeVisible();
  await expect(page.getByText('Reformer · Inicial').first()).toBeVisible();
  await expect(page.getByText('Reformer mañana').first()).toBeVisible();
  await expect(page.getByText(/6 de 8 ocupadas/).first()).toBeVisible();
  await expect(page.getByText('2 plazas libres').first()).toBeVisible();
  await expect(page.getByText('Completa').first()).toBeVisible();
  await page.getByRole('button', { name: 'Semana' }).click();
  await expect(
    page.getByRole('region', { name: 'Agenda semanal' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Día' }).click();
  await expect(
    page.getByRole('heading', { name: 'Sesiones de hoy' }),
  ).toBeVisible();
});

test('alumnos con teléfono obligatorio se buscan, se editan y rechazan teléfonos duplicados', async ({
  page,
}) => {
  const original = 'Alumna e2e Cobalto';
  const edited = 'Alumna e2e Cobalto Norte';
  await page.goto('/');
  await page.getByRole('button', { name: 'Alumnos', exact: true }).click();
  await page.getByLabel('Nombre', { exact: true }).fill(original);
  await page.getByLabel('Teléfono', { exact: true }).fill('+34611112222');
  await page.getByRole('checkbox', { name: /Reformer mañana/ }).check();
  await page.getByRole('button', { name: 'Crear alumno' }).click();
  await expect(page.getByText(original)).toBeVisible();
  await expect(page.getByText('+34611112222')).toBeVisible();
  await page
    .getByRole('textbox', { name: 'Buscar alumno o grupo' })
    .fill('Cobalto');
  const row = page.locator('.student-item').filter({ hasText: original });
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: 'Editar' }).click();
  await page.getByLabel('Nombre', { exact: true }).fill(edited);
  await page
    .getByLabel('Motivo de los cambios')
    .fill('Actualización sintética del perfil');
  await page.getByRole('button', { name: 'Guardar cambios' }).click();
  const updatedRow = page.locator('.student-item').filter({ hasText: edited });
  await expect(updatedRow).toBeVisible();
  await expect(updatedRow.getByText('Reformer mañana')).toBeVisible();
  await page
    .getByLabel('Nombre', { exact: true })
    .fill('Otra alumna sintética');
  await page.getByLabel('Teléfono', { exact: true }).fill('+34611112222');
  await page.getByRole('button', { name: 'Crear alumno' }).click();
  await expect(page.getByRole('alert')).toContainText('Ya existe un alumno');
});

test('grupos guardan horario, recurrencia, aforo y cambios de participantes', async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Grupos y horarios' }).click();
  await page.getByLabel('Nombre del grupo').fill('Grupo e2e Jade');
  await page.getByLabel('Nivel').selectOption('Intermedio');
  await page.getByLabel('Modalidad').selectOption('Suelo');
  await page.getByRole('button', { name: 'Todos los días' }).click();
  await expect(page.locator('.weekly-schedule-day input:checked')).toHaveCount(
    7,
  );
  await page.getByRole('button', { name: 'Lunes a viernes' }).click();
  await expect(page.locator('.weekly-schedule-day input:checked')).toHaveCount(
    5,
  );
  const starts = page.getByLabel(/Hora de inicio/);
  const durations = page.getByLabel('Duración (min)');
  await expect(starts).toHaveCount(5);
  await expect(durations).toHaveCount(5);
  for (const [index, value] of [
    '09:00',
    '10:30',
    '11:00',
    '12:00',
    '17:00',
  ].entries())
    await starts.nth(index).fill(value);
  for (const [index, value] of ['45', '60', '60', '60', '60'].entries())
    await durations.nth(index).fill(value);
  await page.getByLabel('Copiar horario de').selectOption({ label: 'Lunes' });
  await page.getByRole('button', { name: 'Copiar al resto' }).click();
  await expect(page.getByLabel('Hora de inicio · Martes')).toHaveValue('09:00');
  await expect(durations.nth(1)).toHaveValue('45');
  await starts.nth(1).fill('10:30');
  await starts.nth(2).fill('11:00');
  await starts.nth(3).fill('12:00');
  await starts.nth(4).fill('17:00');
  for (let index = 0; index < 5; index += 1)
    await durations.nth(index).fill('60');
  await expect(page.locator('.weekly-schedule-summary')).toContainText(
    'Miércoles',
  );
  await expect(page.locator('.weekly-schedule-summary')).toContainText(
    '11:00–12:00',
  );
  await page.getByLabel('Aforo').fill('2');
  await page.getByRole('checkbox', { name: 'Alumna de prueba 01' }).check();
  await page.getByRole('button', { name: 'Crear grupo' }).click();
  const card = page
    .locator('.group-card')
    .filter({ hasText: 'Grupo e2e Jade' });
  await expect(card).toContainText('Intermedio');
  await expect(card).toContainText('Suelo');
  await expect(card).toContainText('Semanal');
  await expect(card).toContainText('1 de 2 plazas asignadas');
  await expect(card).toContainText('Miércoles');
  await expect(card).toContainText('11:00–12:00');
  await card.getByRole('button', { name: 'Editar grupo' }).click();
  await page.getByRole('checkbox', { name: 'Alumna de prueba 01' }).uncheck();
  await page.getByRole('checkbox', { name: 'Alumna de prueba 02' }).check();
  await page.getByLabel('Hora de inicio · Lunes').fill('09:30');
  await page.locator('#group-duration-0').fill('75');
  await page.getByLabel('Hora de inicio · Miércoles').fill('11:30');
  await page.locator('#group-duration-2').fill('90');
  await expect(page.locator('.weekly-schedule-summary')).toContainText(
    '09:30–10:45',
  );
  await expect(page.locator('.weekly-schedule-summary')).toContainText(
    '11:30–13:00',
  );
  await page
    .getByLabel('Motivo de los cambios')
    .fill('Actualización sintética del horario');
  await page.getByRole('button', { name: 'Guardar cambios' }).click();
  const updated = page
    .locator('.group-card')
    .filter({ hasText: 'Grupo e2e Jade' });
  await expect(updated).toContainText('Alumna de prueba 02');
  await expect(updated).toContainText('09:30–10:45');
  await expect(updated).toContainText('11:30–13:00');
  await updated.getByText(/sesiones próximas/).click();
  await expect(updated.locator('.schedule-details')).toContainText(
    '09:30–10:45',
  );
  await expect(updated.locator('.schedule-details')).toContainText(
    '11:30–13:00',
  );
});

test('ausencia válida libera plaza y una solicitud con menos de 24 horas no cambia la sesión', async ({
  page,
}) => {
  const targetDate = addDays(testToday(), 2);
  const targetDay = dayKey(targetDate);
  const listed = await page.request.get(
    `/api/sessions?start=${targetDay}&end=${targetDay}`,
    { headers: await bearerHeaders(page) },
  );
  const sessions = (await listed.json()) as {
    id: number;
    startsAt: string;
    group: { name: string };
    students: { id: number; name: string; absent: boolean }[];
    occupancy: number;
  }[];
  const origin = sessions.find(
    (session) =>
      session.group.name === 'Reformer mañana' &&
      session.startsAt.includes('T08:30:00'),
  )!;
  const freeStudent = origin.students.find(
    (student) => !student.absent && student.name !== 'Alumna de prueba 01',
  )!;
  expect(freeStudent).toBeTruthy();
  const previousOccupancy = origin.occupancy;

  await page.goto('/');
  for (let day = 0; day < 2; day += 1) {
    await page.getByRole('button', { name: 'Día siguiente' }).click();
  }
  const row = page
    .locator('.session-card')
    .filter({ hasText: 'Reformer mañana' });
  await row.locator('.session-summary').click();
  await row
    .locator('.roster-list li')
    .filter({ hasText: freeStudent.name })
    .getByRole('button', { name: 'Registrar ausencia' })
    .click();
  await expect(page.getByRole('dialog')).toContainText(freeStudent.name);
  await page.getByRole('button', { name: 'Confirmar ausencia' }).click();
  await expect(row).toContainText(`${previousOccupancy - 1} de 8`);
  await expect(row).toContainText(`${9 - previousOccupancy} plazas libres`);

  const todayKey = dayKey(testToday());
  const tomorrowKey = dayKey(addDays(testToday(), 1));
  const nearResponse = await page.request.get(
    `/api/sessions?start=${todayKey}&end=${tomorrowKey}`,
    { headers: await bearerHeaders(page) },
  );
  const nearSessions = (await nearResponse.json()) as {
    id: number;
    startsAt: string;
    group: { name: string };
    students: { id: number; name: string; absent: boolean }[];
    occupancy: number;
  }[];
  const nearSession = nearSessions.find((session) => {
    const hours =
      (new Date(session.startsAt).getTime() - testToday().getTime()) /
      3_600_000;
    return (
      session.group.name === 'Suelo intermedio' &&
      hours > 0 &&
      hours < 24 &&
      !session.students.some((student) => student.absent)
    );
  })!;
  expect(nearSession).toBeTruthy();
  // The seed has a rejected absence for Alumna 07 in this class; choose a fresh row.
  const nearStudent = nearSession.students.find(
    (student) => !student.absent && student.name !== 'Alumna de prueba 07',
  )!;
  expect(nearStudent).toBeTruthy();
  const before = nearSession.occupancy;
  const nearDay = nearSession.startsAt.slice(0, 10);
  const gap = Math.round(
    (new Date(`${nearDay}T12:00:00`).getTime() -
      new Date(`${todayKey}T12:00:00`).getTime()) /
      86_400_000,
  );
  const pageOffset = gap - 2;
  for (let step = 0; step < Math.abs(pageOffset); step += 1)
    await page
      .getByRole('button', {
        name: pageOffset > 0 ? 'Día siguiente' : 'Día anterior',
      })
      .click();
  const nearTime = new Intl.DateTimeFormat('es-ES', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(nearSession.startsAt));
  const nearRow = page
    .locator('.session-row')
    .filter({ hasText: 'Suelo intermedio' })
    .filter({ hasText: nearTime });
  await nearRow.locator('.session-summary').click();
  const registerButton = nearRow
    .locator('.roster-list li')
    .filter({ hasText: nearStudent.name })
    .getByRole('button', { name: 'Registrar ausencia' });
  await registerButton.click();
  await page.getByRole('button', { name: 'Confirmar ausencia' }).click();
  await expect(page.getByRole('alert')).toContainText('24 horas');
  const after = await page.request.get(`/api/sessions/${nearSession.id}`, {
    headers: await bearerHeaders(page),
  });
  expect((await after.json()).occupancy).toBe(before);
  expect(freeStudent.id).toBeTruthy();
});

test('recuperación incluye el séptimo día, confirma plaza y no muestra cancelación', async ({
  page,
}) => {
  await page.goto('/');
  await page
    .getByRole('button', { name: 'Ausencias y recuperaciones' })
    .click();
  const absence = page
    .locator('.absence-card')
    .filter({ hasText: 'Alumna de prueba 01' })
    .filter({ hasText: 'Reformer mañana' })
    .filter({ hasText: 'jueves, 19 de noviembre · 08:30' });
  await absence.getByRole('button', { name: 'Buscar recuperación' }).click();
  await expect(
    absence.getByRole('heading', { name: 'Sesiones compatibles' }),
  ).toBeVisible();
  const eligible = absence
    .locator('.recovery-option')
    .filter({ hasText: 'Reformer inicial tarde' });
  const formatDay = new Intl.DateTimeFormat('es-ES', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  });
  const inclusiveDay = formatDay.format(addDays(testToday(), 9));
  const afterDeadlineDay = formatDay.format(addDays(testToday(), 10));
  const inclusiveOption = eligible.filter({ hasText: inclusiveDay });
  await expect(inclusiveOption).toHaveCount(1);
  await expect(inclusiveOption.locator('strong')).toContainText(inclusiveDay);
  await expect(eligible.filter({ hasText: afterDeadlineDay })).toHaveCount(0);
  await inclusiveOption.getByRole('button', { name: 'Elegir sesión' }).click();
  await expect(page.getByRole('dialog')).toContainText(
    'La reserva confirmada no se puede cancelar',
  );
  await page.getByRole('button', { name: 'Confirmar reserva' }).click();
  await expect(page.getByRole('status')).toContainText(
    'Recuperación confirmada',
  );
  await expect(absence).toContainText('confirmada');
  await expect(
    absence.getByRole('button', { name: /cancelar|anular/i }),
  ).toHaveCount(0);
});

test('calendario marca día no lectivo y habilita una sesión sin suspender recurrencias', async ({
  page,
}) => {
  const holiday = addDays(testToday(), 21);
  const day = dayKey(holiday);
  await page.goto('/');
  await page.getByRole('button', { name: 'Calendario del centro' }).click();
  await page.getByLabel('Fecha', { exact: true }).fill(day);
  await page.getByLabel('Nota').fill('Festivo de prueba E2E');
  await page.getByRole('button', { name: 'Guardar día no lectivo' }).click();
  await expect(page.getByRole('status')).toContainText(
    'día quedó marcado como no lectivo',
  );
  await page
    .getByLabel('Grupo', { exact: true })
    .selectOption({ label: 'Reformer mañana · Inicial · Reformer' });
  await page.getByLabel('Fecha y hora').fill(`${day}T12:00`);
  await page.getByRole('button', { name: 'Habilitar sesión' }).click();
  await expect(page.getByRole('status')).toContainText('habilitó una sesión');
  const holidayCard = page
    .locator('.calendar-day-item')
    .filter({ hasText: 'Festivo de prueba E2E' });
  await expect(holidayCard).toContainText('Habilitada manualmente');
  await expect(holidayCard).toContainText('Sesión recurrente');
});

test('navegación móvil mantiene cinco accesos táctiles y el foco visible', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  const mobileNavigation = page.getByRole('navigation', {
    name: 'Navegación móvil',
  });
  await expect(mobileNavigation).toBeVisible();
  await expect(mobileNavigation.getByRole('button')).toHaveCount(7);
  await mobileNavigation.getByRole('button', { name: /Alumnos/ }).click();
  await expect(
    page.getByRole('heading', { name: 'Alumnos', level: 1 }),
  ).toBeVisible();
  await page.keyboard.press('Tab');
  const outline = await page.evaluate(
    () => getComputedStyle(document.activeElement!).outlineStyle,
  );
  expect(outline).not.toBe('none');
  const widths = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(widths.content).toBeLessThanOrEqual(widths.viewport);
});

test('grupos permiten crear una clase puntual y respetan la fecha final inclusive', async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Grupos y horarios' }).click();
  const punctualName = `Clase puntual e2e ${Date.now()}`;
  const punctualDay = dayKey(addDays(testToday(), 3));
  await page.getByLabel('Nombre del grupo').fill(punctualName);
  await page.getByLabel('Programación').selectOption('Puntual');
  await page.getByLabel('Fecha de la clase').fill(punctualDay);
  await page.getByLabel('Hora de inicio').fill('15:00');
  await page.getByLabel('Duración (min)').fill('60');
  await page.getByLabel('Aforo').fill('4');
  await page.getByRole('button', { name: 'Crear grupo' }).click();
  const punctualCard = page
    .locator('.group-card')
    .filter({ hasText: punctualName });
  await expect(page.getByRole('status')).toContainText(
    'Se creó la clase puntual.',
  );
  await expect(punctualCard).toContainText('Clase puntual');

  const headers = await bearerHeaders(page);
  const punctualList = await page.request.get(
    `/api/groups?q=${encodeURIComponent(punctualName)}`,
    { headers },
  );
  const punctualGroups = (await punctualList.json()) as { id: number }[];
  expect(punctualGroups).toHaveLength(1);
  const punctualSessions = await page.request.get(
    `/api/sessions?start=${punctualDay}&end=${punctualDay}&group_id=${punctualGroups[0].id}`,
    { headers },
  );
  expect(await punctualSessions.json()).toHaveLength(1);

  const recurringName = `Grupo con fin e2e ${Date.now()}`;
  const lastDay = dayKey(addDays(testToday(), 14));
  await page.getByLabel('Nombre del grupo').fill(recurringName);
  await page.getByLabel(/Fecha final/).fill(lastDay);
  await page.getByLabel('Duración (min)').fill('60');
  await page.getByLabel('Aforo').fill('4');
  await page.getByRole('button', { name: 'Crear grupo' }).click();
  const recurringCard = page
    .locator('.group-card')
    .filter({ hasText: recurringName });
  await expect(page.getByRole('status')).toContainText(
    'Se creó el grupo y sus sesiones recurrentes.',
  );
  await expect(recurringCard).toContainText('incluido');

  const recurringList = await page.request.get(
    `/api/groups?q=${encodeURIComponent(recurringName)}`,
    { headers },
  );
  const recurringGroups = (await recurringList.json()) as { id: number }[];
  expect(recurringGroups).toHaveLength(1);
  const sessionsResponse = await page.request.get(
    `/api/sessions?start=${dayKey(testToday())}&end=${dayKey(addDays(new Date(lastDay), 7))}&group_id=${recurringGroups[0].id}`,
    { headers },
  );
  const sessions = (await sessionsResponse.json()) as { startsAt: string }[];
  expect(sessions.map((session) => session.startsAt.slice(0, 10))).toEqual([
    dayKey(addDays(testToday(), 7)),
    lastDay,
  ]);
});

test('Agenda permite registrar una ausencia rápida en una clase elegible del alumno', async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Ausencia rápida' }).click();
  const dialog = page.getByRole('dialog', { name: 'Ausencia rápida' });
  await dialog.getByLabel('Alumno').fill('Alumna de prueba 02');
  await dialog.getByRole('button', { name: 'Buscar alumno' }).click();
  await dialog
    .getByRole('list', { name: 'Resultados de alumnos' })
    .getByRole('button', { name: /Alumna de prueba 02/ })
    .click();
  await expect(
    dialog.getByRole('heading', { name: 'Clases de Alumna de prueba 02' }),
  ).toBeVisible();

  const nextWeekDay = dayKey(addDays(testToday(), 7));
  const sessionDay = new Intl.DateTimeFormat('es-ES', {
    timeZone: 'Europe/Madrid',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date(`${nextWeekDay}T12:00:00+01:00`));
  const eligibleSession = dialog
    .locator('.quick-absence-session')
    .filter({ hasText: 'Reformer mañana' })
    .filter({ hasText: sessionDay });
  await expect(eligibleSession).toBeVisible();
  await eligibleSession.click();
  await dialog.getByRole('button', { name: 'Confirmar ausencia' }).click();
  await expect(page.getByRole('status')).toContainText(
    'Ausencia registrada para Alumna de prueba 02.',
  );
  await expect(dialog).toHaveCount(0);
});
