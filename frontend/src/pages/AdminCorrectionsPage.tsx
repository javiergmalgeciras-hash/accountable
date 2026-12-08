import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { adminApi } from '../api/admin';
import { api } from '../api/client';
import { dateKey, shiftDate } from '../domain/dates';
import type { Group, PilatesSession, Student } from '../types';
import {
  AbsenceCorrectionForm,
  CorrectionTabs,
  GroupCorrectionForm,
  RecoveryCorrectionForm,
  StudentProfileCorrectionForm,
  type CorrectionKind,
  type CorrectionSubmit,
} from './AdminCorrectionForms';

export function AdminCorrectionsPage() {
  const [kind, setKind] = useState<CorrectionKind>('student');
  const [students, setStudents] = useState<Student[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [sessions, setSessions] = useState<PilatesSession[]>([]);
  const [records, setRecords] = useState<Awaited<
    ReturnType<typeof adminApi.correctionRecords>
  > | null>(null);
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(() => {
    const start = dateKey(new Date());
    const end = dateKey(shiftDate(new Date(), 42));
    return Promise.all([
      api.students(),
      api.groups(),
      adminApi.correctionRecords(),
      api.sessions(start, end),
    ])
      .then(([studentRows, groupRows, correctionRows, sessionRows]) => {
        setStudents(studentRows);
        setGroups(groupRows);
        setRecords(correctionRows);
        setSessions(sessionRows);
        setError('');
      })
      .catch((cause: unknown) => {
        setError(
          cause instanceof Error
            ? cause.message
            : 'No se pudieron cargar las correcciones.',
        );
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const submit: CorrectionSubmit = async (event, action, success) => {
    event.preventDefault();
    if (!reason.trim()) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await action();
      setNotice(success);
      setReason('');
      await load();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'No se pudo aplicar la corrección.',
      );
    } finally {
      setSaving(false);
    }
  };

  function chooseTab(next: CorrectionKind) {
    setKind(next);
    setError('');
    setNotice('');
  }

  const forms: Record<CorrectionKind, ReactNode> = {
    student: (
      <StudentProfileCorrectionForm
        students={students}
        reason={reason}
        onReasonChange={setReason}
        onSubmit={submit}
        saving={saving}
      />
    ),
    group: (
      <GroupCorrectionForm
        groups={groups}
        reason={reason}
        onReasonChange={setReason}
        onSubmit={submit}
        saving={saving}
      />
    ),
    absence: (
      <AbsenceCorrectionForm
        absences={records?.absences ?? []}
        reason={reason}
        onReasonChange={setReason}
        onSubmit={submit}
        saving={saving}
      />
    ),
    recovery: (
      <RecoveryCorrectionForm
        recoveries={records?.recoveries ?? []}
        sessions={sessions}
        reason={reason}
        onReasonChange={setReason}
        onSubmit={submit}
        saving={saving}
      />
    ),
  };

  return (
    <div className="page-content admin-corrections">
      <header className="page-heading">
        <div>
          <h1>Correcciones administrativas</h1>
          <p>Registra el motivo de cada cambio y conserva el historial.</p>
        </div>
      </header>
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
      {loading && !records ? (
        <section className="panel correction-workspace">
          <p role="status">Cargando registros para corregir…</p>
        </section>
      ) : error && !records ? (
        <section className="panel correction-workspace">
          <button className="button secondary" onClick={() => void load()}>
            Reintentar
          </button>
        </section>
      ) : (
        <section className="panel correction-workspace">
          <CorrectionTabs active={kind} onChange={chooseTab} />
          <div className="correction-form-panel">
            {(Object.keys(forms) as CorrectionKind[]).map((formKind) => (
              <div
                key={formKind}
                id={`correction-panel-${formKind}`}
                role="tabpanel"
                aria-labelledby={`correction-tab-${formKind}`}
                hidden={kind !== formKind}
              >
                {forms[formKind]}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
