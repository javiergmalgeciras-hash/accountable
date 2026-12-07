import { useState } from 'react';
import { downloadExport, type ExportFormat } from '../api/exports';

export function ExportPanel() {
  const [loading, setLoading] = useState<ExportFormat | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function download(format: ExportFormat) {
    setLoading(format);
    setError('');
    setNotice('');
    try {
      const file = await downloadExport(format);
      const url = URL.createObjectURL(file.blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = file.filename;
      link.click();
      URL.revokeObjectURL(url);
      setNotice(`Copia descargada: ${file.filename}`);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'No se pudo generar la copia.',
      );
    } finally {
      setLoading(null);
    }
  }

  return (
    <div className="page-content">
      <header className="page-heading">
        <div>
          <h1>Copias de seguridad y exportación</h1>
          <p>
            Descarga una copia protegida de los datos de negocio del centro.
          </p>
        </div>
      </header>
      <section className="panel export-panel" aria-label="Descargas de copias">
        <p>
          Las copias contienen datos personales. Guárdalas en una ubicación
          restringida y elimina de forma segura las versiones que ya no
          necesites.
        </p>
        <div className="export-actions">
          <button
            className="button primary"
            type="button"
            disabled={loading !== null}
            onClick={() => void download('xlsx')}
          >
            {loading === 'xlsx'
              ? 'Preparando Excel…'
              : 'Descargar Excel (.xlsx)'}
          </button>
          <button
            className="button secondary"
            type="button"
            disabled={loading !== null}
            onClick={() => void download('json')}
          >
            {loading === 'json' ? 'Preparando JSON…' : 'Descargar copia JSON'}
          </button>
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
      </section>
    </div>
  );
}
