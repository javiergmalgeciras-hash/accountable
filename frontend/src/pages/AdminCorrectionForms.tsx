import { useMemo, useState, type FormEvent, type KeyboardEvent } from 'react';
import { adminApi } from '../api/admin';
import { dateKey, formatDateTime, parseCenterDateTime } from '../domain/dates';
import type { Group, PilatesSession, Student } from '../types';

export type CorrectionKind = 'student' | 'group' | 'absence' | 'recovery';
export type CorrectionRecords = Awaited<
  ReturnType<typeof adminApi.correctionRecords>
>;
export type CorrectionSubmit = (
  event: FormEvent<HTMLFormElement>,
  action: () => Promise<unknown>,
  success: string,
) => void;

const tabs: { id: CorrectionKind; label: string }[] = [
  { id: 'student', label: 'Perfil del alumno' },
  { id: 'group', label: 'Grupo' },
  { id: 'absence', label: 'Ausencia' },
  { id: 'recovery', label: 'Recuperación' },
];

interface SharedFormProps {
  reason: string;
  onReasonChange: (reason: string) => void;
  onSubmit: CorrectionSubmit;
  saving: boolean;
}

function ReasonField({
  reason,
  onChange,
}: {
  reason: string;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      Motivo de la corrección
      <textarea
        required
        maxLength={1000}
        value={reason}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

export function CorrectionTabs({
  active,
  onChange,
}: {
  active: CorrectionKind;
  onChange: (kind: CorrectionKind) => void;
}) {
  function handleKeyDown(
    event: KeyboardEvent<HTMLButtonElement>,
    tab: CorrectionKind,
  ) {
    const direction =
      event.key === 'ArrowRight' || event.key === 'ArrowDown'
        ? 1
        : event.key === 'ArrowLeft' || event.key === 'ArrowUp'
          ? -1
          : 0;
    if (!direction) return;
    event.preventDefault();
    const index = tabs.findIndex((item) => item.id === tab);
    const next = tabs[(index + direction + tabs.length) % tabs.length];
    event.currentTarget.parentElement
      ?.querySelector<HTMLButtonElement>(`#correction-tab-${next.id}`)
      ?.focus();
    onChange(next.id);
  }

  return (
    <div
      className="correction-tabs"
      role="tablist"
      aria-label="Tipo de corrección"
    >
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          id={`correction-tab-${tab.id}`}
          aria-controls={`correction-panel-${tab.id}`}
          aria-selected={active === tab.id}
          className={active === tab.id ? 'selected' : ''}
          onKeyDown={(event) => handleKeyDown(event, tab.id)}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

export function StudentProfileCorrectionForm({
  students,
  reason,
  onReasonChange,
  onSubmit,
  saving,
}: SharedFormProps & { students: Student[] }) {
  const [studentId, setStudentId] = useState(() =>
    String(students[0]?.id ?? ''),
  );
  const [name, setName] = useState(() => students[0]?.name ?? '');
  const [phone, setPhone] = useState(() => students[0]?.phone ?? '');
  const student = students.find((item) => String(item.id) === studentId);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    if (!student) return;
    onSubmit(
      event,
      () =>
        adminApi.correctStudentProfile(student.id, {
          name: name.trim(),
          phone: phone.trim(),
          reason: reason.trim(),
        }),
      'Datos del alumno corregidos.',
    );
  }

  function selectStudent(id: string) {
    setStudentId(id);
    const selected = students.find((item) => String(item.id) === id);
    if (selected) {
      setName(selected.name);
      setPhone(selected.phone);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>Corregir perfil del alumno</h2>
      <label>
        Alumno
        <select
          value={studentId}
          onChange={(event) => selectStudent(event.target.value)}
          required
        >
          {students.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      <div className="correction-fields">
        <label>
          Nombre
          <input
            required
            maxLength={120}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <label>
          Teléfono
          <input
            required
            maxLength={40}
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
          />
        </label>
      </div>
      <ReasonField reason={reason} onChange={onReasonChange} />
      <button className="button primary" disabled={saving || !student}>
        {saving ? 'Guardando…' : 'Guardar corrección de perfil'}
      </button>
    </form>
  );
}

export function GroupCorrectionForm({
  groups,
  reason,
  onReasonChange,
  onSubmit,
  saving,
}: SharedFormProps & { groups: Group[] }) {
  const [groupId, setGroupId] = useState(() => String(groups[0]?.id ?? ''));
  const [name, setName] = useState(() => groups[0]?.name ?? '');
  const [level, setLevel] = useState(() => groups[0]?.level ?? '');
  const [modality, setModality] = useState(() => groups[0]?.modality ?? '');
  const [capacity, setCapacity] = useState(() =>
    String(groups[0]?.capacity ?? ''),
  );
  const group = groups.find((item) => String(item.id) === groupId);

  function selectGroup(id: string) {
    setGroupId(id);
    const selected = groups.find((item) => String(item.id) === id);
    if (!selected) return;
    setName(selected.name);
    setLevel(selected.level);
    setModality(selected.modality);
    setCapacity(String(selected.capacity));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    if (!group || !window.confirm('¿Aplicar la corrección al grupo?')) {
      event.preventDefault();
      return;
    }
    onSubmit(
      event,
      () =>
        adminApi.correctGroup(group.id, {
          name: name.trim(),
          level: level.trim(),
          modality: modality.trim(),
          weeklySchedule: group.weeklySchedule,
          recurrence: group.recurrence,
          endDate: group.endDate,
          oneOffDate: group.oneOffDate,
          classType: group.classType,
          capacity: Number(capacity),
          studentIds: group.studentIds,
          reason: reason.trim(),
        }),
      'Datos del grupo corregidos.',
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>Corregir grupo</h2>
      <label>
        Grupo
        <select
          value={groupId}
          onChange={(event) => selectGroup(event.target.value)}
          required
        >
          {groups.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      <div className="correction-fields">
        <label>
          Nombre
          <input
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <label>
          Nivel
          <input
            required
            value={level}
            onChange={(event) => setLevel(event.target.value)}
          />
        </label>
        <label>
          Modalidad
          <input
            required
            value={modality}
            onChange={(event) => setModality(event.target.value)}
          />
        </label>
        <label>
          Aforo
          <input
            type="number"
            min={group?.classType === 'individual' ? 1 : 2}
            required
            value={capacity}
            onChange={(event) => setCapacity(event.target.value)}
          />
        </label>
      </div>
      <ReasonField reason={reason} onChange={onReasonChange} />
      <button className="button primary" disabled={saving || !group}>
        {saving ? 'Guardando…' : 'Guardar corrección de grupo'}
      </button>
    </form>
  );
}

export function AbsenceCorrectionForm({
  absences,
  reason,
  onReasonChange,
  onSubmit,
  saving,
}: SharedFormProps & { absences: CorrectionRecords['absences'] }) {
  const [absenceId, setAbsenceId] = useState(() =>
    String(absences[0]?.id ?? ''),
  );
  const selectedAbsenceId = absences.some(
    (item) => String(item.id) === absenceId,
  )
    ? absenceId
    : String(absences[0]?.id ?? '');
  const absence = absences.find(
    (item) => String(item.id) === selectedAbsenceId,
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    if (
      !absence ||
      !window.confirm('¿Revocar esta ausencia y restaurar la plaza?')
    ) {
      event.preventDefault();
      return;
    }
    onSubmit(
      event,
      () => adminApi.revokeAbsence(absence.id, { reason: reason.trim() }),
      'Ausencia revocada y plaza restaurada.',
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>Rectificar ausencia</h2>
      <p className="form-hint">
        Solo aparecen ausencias aceptadas sin una recuperación reservada.
      </p>
      <label>
        Ausencia
        <select
          value={selectedAbsenceId}
          onChange={(event) => setAbsenceId(event.target.value)}
          required
        >
          {absences.map((item) => (
            <option key={item.id} value={item.id}>
              {item.studentName} · {item.groupName} ·{' '}
              {formatDateTime(item.sessionStartsAt)}
            </option>
          ))}
        </select>
      </label>
      {absence && (
        <p className="correction-context">
          Derecho {absence.entitlementStatus}; vence el {absence.deadline}.
        </p>
      )}
      <ReasonField reason={reason} onChange={onReasonChange} />
      <button className="button primary" disabled={saving || !absence}>
        {saving ? 'Guardando…' : 'Revocar ausencia'}
      </button>
      {!absences.length && <p>No hay ausencias elegibles para rectificar.</p>}
    </form>
  );
}

export function RecoveryCorrectionForm({
  recoveries,
  sessions,
  reason,
  onReasonChange,
  onSubmit,
  saving,
}: SharedFormProps & {
  recoveries: CorrectionRecords['recoveries'];
  sessions: PilatesSession[];
}) {
  const [recoveryId, setRecoveryId] = useState(() =>
    String(recoveries[0]?.id ?? ''),
  );
  const [destinationId, setDestinationId] = useState('');
  const recovery = recoveries.find((item) => String(item.id) === recoveryId);
  const destinations = useMemo(() => {
    if (!recovery) return [];
    const origin = parseCenterDateTime(recovery.originStartsAt);
    const originDate = dateKey(origin);
    const originEnd =
      recovery.originDurationMinutes === null
        ? null
        : new Date(origin.getTime() + recovery.originDurationMinutes * 60_000);
    const today = new Date();
    return sessions.filter((session) => {
      const startsAt = parseCenterDateTime(session.startsAt);
      const sessionDate = dateKey(startsAt);
      return (
        session.id !== recovery.sessionId &&
        session.enabled &&
        session.freeSeats > 0 &&
        session.classType === recovery.originClassType &&
        startsAt > today &&
        sessionDate >= originDate &&
        sessionDate <= recovery.deadline &&
        (sessionDate !== originDate ||
          (originEnd !== null && startsAt > originEnd))
      );
    });
  }, [recovery, sessions]);
  const selectedDestinationId = destinations.some(
    (session) => String(session.id) === destinationId,
  )
    ? destinationId
    : String(destinations[0]?.id ?? '');

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    if (
      !recovery ||
      !selectedDestinationId ||
      !window.confirm('¿Mover esta reserva a la nueva clase?')
    ) {
      event.preventDefault();
      return;
    }
    onSubmit(
      event,
      () =>
        adminApi.moveRecovery(recovery.id, {
          sessionId: Number(selectedDestinationId),
          reason: reason.trim(),
        }),
      'Reserva de recuperación movida.',
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>Mover reserva de recuperación</h2>
      <p className="form-hint">
        El sistema limita los destinos por tipo, fecha original, plazo y plazas
        disponibles.
      </p>
      <label>
        Reserva
        <select
          value={recoveryId}
          onChange={(event) => setRecoveryId(event.target.value)}
          required
        >
          {recoveries.map((item) => (
            <option key={item.id} value={item.id}>
              {item.studentName} · {item.groupName} ·{' '}
              {formatDateTime(item.sessionStartsAt)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Nueva clase
        <select
          value={selectedDestinationId}
          onChange={(event) => setDestinationId(event.target.value)}
          required
          disabled={!destinations.length}
        >
          {destinations.map((session) => (
            <option key={session.id} value={session.id}>
              {formatDateTime(session.startsAt)} · {session.group.name} ·{' '}
              {session.freeSeats} plazas libres
            </option>
          ))}
        </select>
      </label>
      {recovery && (
        <p className="correction-context">
          Reserva actual: {formatDateTime(recovery.sessionStartsAt)}. Plazo
          original hasta el {recovery.deadline}.
        </p>
      )}
      <ReasonField reason={reason} onChange={onReasonChange} />
      <button
        className="button primary"
        disabled={saving || !recovery || !selectedDestinationId}
      >
        {saving ? 'Guardando…' : 'Mover reserva'}
      </button>
      {!recoveries.length && (
        <p>No hay reservas futuras que se puedan mover.</p>
      )}
      {!!recoveries.length && !destinations.length && (
        <p>
          No hay destinos compatibles con plaza disponible dentro del plazo.
        </p>
      )}
    </form>
  );
}
