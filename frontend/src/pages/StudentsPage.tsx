import { FormEvent, useEffect, useMemo, useState } from 'react';
import { accountsApi } from '../api/accounts';
import { api } from '../api/client';
import {
  normalizeOptionalPhone,
  validateStudentName,
} from '../domain/students';
import type { Group, Student } from '../types';

type Props = { search: string };
const emptyForm = {
  name: '',
  phone: '',
  groupIds: [] as number[],
  reason: '',
};

type StudentAccountDialogProps = {
  student: Student;
  onClose: () => void;
  onCreated: (email: string) => void;
};

function StudentAccountDialog({
  student,
  onClose,
  onCreated,
}: StudentAccountDialogProps) {
  const [email, setEmail] = useState('');
  const [initialPassword, setInitialPassword] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  function finishCreation(
    pending: ReturnType<typeof accountsApi.createStudentAccount>,
  ) {
    void pending
      .then((account) => {
        onCreated(account.email);
        onClose();
      })
      .catch((cause: unknown) => {
        setError(
          cause instanceof Error
            ? cause.message
            : 'No se pudo crear la cuenta de acceso.',
        );
      })
      .finally(() => setSaving(false));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    setError('');
    setSaving(true);
    const pending = accountsApi.createStudentAccount(student.id, {
      email: email.trim(),
      initialPassword,
    });
    setInitialPassword('');
    finishCreation(pending);
  }

  return (
    <div className="dialog-backdrop" role="presentation">
      <section
        className="confirm-dialog student-account-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="student-account-dialog-title"
      >
        <h2 id="student-account-dialog-title">
          Crear acceso para {student.name}
        </h2>
        <p>
          Introduce el correo y una contraseña inicial. La contraseña no se
          guarda en la ficha del alumno. Comunica las credenciales por un medio
          privado; el alumno tendrá que cambiarla al iniciar sesión por primera
          vez.
        </p>
        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
        <form onSubmit={submit} aria-busy={saving}>
          <label htmlFor="student-account-email">Correo electrónico</label>
          <input
            id="student-account-email"
            type="email"
            autoComplete="email"
            maxLength={254}
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <label htmlFor="student-account-initial-password">
            Contraseña inicial
          </label>
          <input
            id="student-account-initial-password"
            type="password"
            autoComplete="new-password"
            maxLength={256}
            required
            value={initialPassword}
            onChange={(event) => setInitialPassword(event.target.value)}
          />
          <div className="form-actions">
            <button className="button primary" type="submit" disabled={saving}>
              {saving ? 'Creando cuenta…' : 'Crear cuenta de acceso'}
            </button>
            <button
              className="button secondary"
              type="button"
              disabled={saving}
              onClick={onClose}
            >
              Cancelar
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

export function StudentsPage({ search }: Props) {
  const [students, setStudents] = useState<Student[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState<Student | null>(null);
  const [accountStudent, setAccountStudent] = useState<Student | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    void Promise.all([api.students(search), api.groups()])
      .then(([listedStudents, listedGroups]) => {
        if (active) {
          setStudents(listedStudents);
          setGroups(listedGroups);
          setError('');
        }
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(
            cause instanceof Error
              ? cause.message
              : 'No se pudieron cargar los alumnos.',
          );
        }
      });
    return () => {
      active = false;
    };
  }, [search]);

  async function load() {
    try {
      const [listedStudents, listedGroups] = await Promise.all([
        api.students(search),
        api.groups(),
      ]);
      setStudents(listedStudents);
      setGroups(listedGroups);
      setError('');
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudieron cargar los alumnos.',
      );
    }
  }

  const groupNames = useMemo(
    () => new Map(groups.map((group) => [group.id, group.name])),
    [groups],
  );

  function startEdit(student: Student) {
    setEditing(student);
    setForm({
      name: student.name,
      phone: student.phone ?? '',
      groupIds: [...student.groupIds],
      reason: '',
    });
    setNotice('');
  }

  function reset() {
    setEditing(null);
    setForm(emptyForm);
    setError('');
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setError('');
    const validation = validateStudentName(form.name);
    if (validation) {
      setError(validation);
      return;
    }
    if (!form.phone.trim()) {
      setError('El teléfono del alumno es obligatorio.');
      return;
    }
    if (editing && !form.reason.trim()) {
      setError('Indica el motivo de los cambios para guardar la auditoría.');
      return;
    }
    try {
      const payload = {
        name: form.name.trim().replace(/\s+/g, ' '),
        phone: normalizeOptionalPhone(form.phone),
        groupIds: form.groupIds,
      };
      if (editing)
        await api.updateStudent(editing.id, {
          ...payload,
          reason: form.reason.trim(),
        });
      else await api.createStudent(payload);
      setNotice(
        editing ? 'Se guardaron los cambios del alumno.' : 'Se creó el alumno.',
      );
      reset();
      await load();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo guardar el alumno.',
      );
    }
  }

  async function deactivate(student: Student) {
    if (
      !window.confirm(
        `¿Dar de baja a ${student.name}? Sus registros anteriores se conservarán.`,
      )
    )
      return;
    setError('');
    const reason = window.prompt(
      `Indica el motivo para dar de baja a ${student.name}.`,
    );
    if (reason === null) return;
    if (!reason.trim()) {
      setError('Indica el motivo de la baja para guardar la auditoría.');
      return;
    }
    try {
      await api.deactivateStudent(student.id, { reason: reason.trim() });
      setNotice(`Se dio de baja a ${student.name}.`);
      await load();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo dar de baja al alumno.',
      );
    }
  }

  function toggleGroup(id: number) {
    setForm((current) => ({
      ...current,
      groupIds: current.groupIds.includes(id)
        ? current.groupIds.filter((groupId) => groupId !== id)
        : [...current.groupIds, id],
    }));
  }

  function accountCreated(studentId: number, email: string) {
    setStudents((current) =>
      current.map((student) =>
        student.id === studentId ? { ...student, hasAccount: true } : student,
      ),
    );
    setNotice(
      `Se creó la cuenta de acceso de ${accountStudent?.name} (${email}). Comunica las credenciales por un medio privado.`,
    );
    setAccountStudent(null);
  }

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Alumnos</h1>
          <p>Busca y mantiene las fichas y asignaciones del centro.</p>
        </div>
        <span className="count-label">
          {students.length} {students.length === 1 ? 'alumno' : 'alumnos'}
        </span>
      </div>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="success-message" role="status">
          {notice}
        </p>
      )}
      <div className="management-layout">
        <section className="panel list-panel" aria-label="Lista de alumnos">
          <div className="section-heading">
            <h2>{search ? 'Resultados' : 'Alumnos activos'}</h2>
            <span>{students.length} registros</span>
          </div>
          {students.length === 0 ? (
            <div className="empty-state">
              <h3>{search ? 'No hay coincidencias' : 'Aún no hay alumnos'}</h3>
              <p>
                {search
                  ? 'Prueba otra búsqueda.'
                  : 'Crea una ficha para empezar a asignar clases.'}
              </p>
            </div>
          ) : (
            <ul className="student-list">
              {students.map((student) => (
                <li className="student-item" key={student.id}>
                  <div className="student-avatar" aria-hidden="true">
                    {student.name.trim().charAt(0).toLocaleUpperCase('es')}
                  </div>
                  <div className="student-copy">
                    <strong>{student.name}</strong>
                    <span>{student.phone || 'Sin teléfono'}</span>
                    <small>
                      {student.groupIds.length
                        ? student.groupIds
                            .map((id) => groupNames.get(id))
                            .filter(Boolean)
                            .join(' · ')
                        : 'Sin grupo asignado'}
                    </small>
                    <small>
                      {student.hasAccount
                        ? 'Cuenta de acceso creada'
                        : 'Sin cuenta de acceso'}
                    </small>
                  </div>
                  <div className="item-actions">
                    <button
                      className="button small secondary"
                      type="button"
                      onClick={() => startEdit(student)}
                    >
                      Editar
                    </button>
                    {!student.hasAccount && student.active && (
                      <button
                        className="button small secondary"
                        type="button"
                        onClick={() => setAccountStudent(student)}
                      >
                        Crear acceso
                      </button>
                    )}
                    <button
                      className="text-button destructive"
                      type="button"
                      onClick={() => void deactivate(student)}
                    >
                      Dar de baja
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section
          className="panel form-panel"
          aria-labelledby="student-form-heading"
        >
          <h2 id="student-form-heading">
            {editing ? 'Editar alumno' : 'Nuevo alumno'}
          </h2>
          <form onSubmit={(event) => void save(event)}>
            <label htmlFor="student-name">Nombre</label>
            <input
              id="student-name"
              name="name"
              autoComplete="name"
              required
              maxLength={120}
              value={form.name}
              onChange={(event) =>
                setForm({ ...form, name: event.target.value })
              }
            />
            <label htmlFor="student-phone">Teléfono</label>
            <input
              id="student-phone"
              name="phone"
              type="tel"
              autoComplete="tel"
              maxLength={40}
              required
              pattern="[+0-9().\\s-]{8,40}"
              value={form.phone}
              onChange={(event) =>
                setForm({ ...form, phone: event.target.value })
              }
            />
            <fieldset className="checkbox-group">
              <legend>Grupos asignados</legend>
              {groups.map((group) => (
                <label className="check-row" key={group.id}>
                  <input
                    type="checkbox"
                    checked={form.groupIds.includes(group.id)}
                    onChange={() => toggleGroup(group.id)}
                  />
                  <span>
                    {group.name}
                    <small>
                      {group.level} · {group.modality}
                    </small>
                  </span>
                </label>
              ))}
              {groups.length === 0 && (
                <p className="muted">Crea un grupo para poder asignarlo.</p>
              )}
            </fieldset>
            {editing && (
              <>
                <label htmlFor="student-edit-reason">
                  Motivo de los cambios
                </label>
                <textarea
                  id="student-edit-reason"
                  required
                  maxLength={1000}
                  value={form.reason}
                  onChange={(event) =>
                    setForm({ ...form, reason: event.target.value })
                  }
                />
              </>
            )}
            <div className="form-actions">
              <button className="button primary" type="submit">
                {editing ? 'Guardar cambios' : 'Crear alumno'}
              </button>
              {editing && (
                <button
                  className="button secondary"
                  type="button"
                  onClick={reset}
                >
                  Cancelar
                </button>
              )}
            </div>
          </form>
          <p className="form-hint">
            El nombre y el teléfono son obligatorios. Se admiten nombres
            repetidos; el teléfono se normaliza al guardar.
          </p>
        </section>
      </div>
      {accountStudent && (
        <StudentAccountDialog
          student={accountStudent}
          onClose={() => setAccountStudent(null)}
          onCreated={(email) => accountCreated(accountStudent.id, email)}
        />
      )}
    </div>
  );
}
