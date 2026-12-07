export const CENTER_TIME_ZONE = 'Europe/Madrid';

type DateTimeParts = {
  year: number;
  month: number;
  day: number;
  hour: number;
  minute: number;
  second: number;
};

const centerDateTimeFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: CENTER_TIME_ZONE,
  calendar: 'gregory',
  numberingSystem: 'latn',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
});

function dateTimePartsAt(timestamp: number): DateTimeParts {
  const parts = centerDateTimeFormatter.formatToParts(new Date(timestamp));
  const value = (type: Intl.DateTimeFormatPartTypes) =>
    Number(parts.find((part) => part.type === type)?.value);
  return {
    year: value('year'),
    month: value('month'),
    day: value('day'),
    hour: value('hour'),
    minute: value('minute'),
    second: value('second'),
  };
}

function wallTimestamp(parts: DateTimeParts, milliseconds = 0): number {
  const date = new Date(0);
  date.setUTCFullYear(parts.year, parts.month - 1, parts.day);
  date.setUTCHours(parts.hour, parts.minute, parts.second, milliseconds);
  return date.getTime();
}

function sameDateTime(left: DateTimeParts, right: DateTimeParts): boolean {
  return (
    left.year === right.year &&
    left.month === right.month &&
    left.day === right.day &&
    left.hour === right.hour &&
    left.minute === right.minute &&
    left.second === right.second
  );
}

/**
 * Parses ISO timestamps as instants when they carry an offset. Legacy/local
 * timestamps without one are wall-clock times in the school's timezone.
 */
export function parseCenterDateTime(value: string): Date {
  if (/(?:[zZ]|[+-]\d{2}(?::?\d{2})?)$/.test(value)) {
    return new Date(value);
  }

  const match =
    /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?$/.exec(
      value,
    );
  if (!match) return new Date(value);

  const parts: DateTimeParts = {
    year: Number(match[1]),
    month: Number(match[2]),
    day: Number(match[3]),
    hour: Number(match[4]),
    minute: Number(match[5]),
    second: Number(match[6] ?? 0),
  };
  const milliseconds = Number((match[7] ?? '').padEnd(3, '0').slice(0, 3));
  const wallTime = wallTimestamp(parts, milliseconds);
  const normalized = new Date(wallTime);
  if (
    !sameDateTime(parts, {
      year: normalized.getUTCFullYear(),
      month: normalized.getUTCMonth() + 1,
      day: normalized.getUTCDate(),
      hour: normalized.getUTCHours(),
      minute: normalized.getUTCMinutes(),
      second: normalized.getUTCSeconds(),
    })
  ) {
    return new Date(Number.NaN);
  }

  const wholeSecond = wallTime - milliseconds;
  const offsets = new Set<number>();
  for (const hours of [-36, -24, -12, 0, 12, 24, 36]) {
    const sample = wholeSecond + hours * 60 * 60 * 1000;
    offsets.add(wallTimestamp(dateTimePartsAt(sample)) - sample);
  }

  const candidates = [...offsets].map((offset) => {
    const timestamp = wallTime - offset;
    const localWallTime = wallTimestamp(dateTimePartsAt(timestamp));
    return { timestamp, difference: localWallTime - wholeSecond };
  });

  // Match ZoneInfo's fold=0 behavior: choose the earlier occurrence in an
  // autumn overlap, and move a nonexistent spring time forward by the gap.
  const exact = candidates
    .filter((candidate) => candidate.difference === 0)
    .sort((left, right) => left.timestamp - right.timestamp);
  const later = candidates
    .filter((candidate) => candidate.difference > 0)
    .sort(
      (left, right) =>
        left.difference - right.difference || left.timestamp - right.timestamp,
    );
  const earlier = candidates
    .filter((candidate) => candidate.difference < 0)
    .sort(
      (left, right) =>
        right.difference - left.difference || left.timestamp - right.timestamp,
    );
  const resolved = exact[0] ?? later[0] ?? earlier[0];
  return resolved ? new Date(resolved.timestamp) : new Date(Number.NaN);
}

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
  }).format(parseCenterDateTime(value));
}
