export const CENTER_TIME_ZONE = 'Europe/Madrid';

function centerDateParts(date: Date): {
  year: number;
  month: number;
  day: number;
} {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: CENTER_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(date);
  return {
    year: Number(parts.find((part) => part.type === 'year')?.value),
    month: Number(parts.find((part) => part.type === 'month')?.value),
    day: Number(parts.find((part) => part.type === 'day')?.value),
  };
}

export function centerWeekday(date: Date): number {
  const weekday = new Intl.DateTimeFormat('en-US', {
    timeZone: CENTER_TIME_ZONE,
    weekday: 'short',
  }).format(date);
  return ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].indexOf(weekday);
}

export function dateKey(date: Date): string {
  const parts = centerDateParts(date);
  const year = parts.year;
  const month = String(parts.month).padStart(2, '0');
  const day = String(parts.day).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function shiftDate(date: Date, days: number): Date {
  const parts = centerDateParts(date);
  return new Date(Date.UTC(parts.year, parts.month - 1, parts.day + days, 12));
}

export function mondayOf(date: Date): Date {
  const parts = centerDateParts(date);
  const weekday = centerWeekday(
    new Date(Date.UTC(parts.year, parts.month - 1, parts.day, 12)),
  );
  return shiftDate(date, -((weekday + 6) % 7));
}

export function formatDay(
  date: Date,
  options: Intl.DateTimeFormatOptions = {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  },
): string {
  return new Intl.DateTimeFormat('es-ES', {
    timeZone: CENTER_TIME_ZONE,
    ...options,
  }).format(date);
}

export function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat('es-ES', {
    timeZone: CENTER_TIME_ZONE,
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}
