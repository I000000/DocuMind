'use client';

import { useEffect, useState, useCallback } from 'react';
import { listDocuments, deleteDocument, DocumentDto } from '@/lib/api';
import { SummarizeModal } from './SummarizeModal';

const STATUS: Record<string, { text: string; cls: string }> = {
  pending:    { text: 'В очереди',  cls: 'bg-gray-100 text-gray-700' },
  processing: { text: 'Обработка',  cls: 'bg-blue-100 text-blue-700' },
  ready:      { text: 'Готов',      cls: 'bg-green-100 text-green-700' },
  failed:     { text: 'Ошибка',     cls: 'bg-red-100 text-red-700' },
  unknown:    { text: 'Неизвестно', cls: 'bg-gray-100 text-gray-500' },
};

export function DocumentList({
  refreshKey,
  onDeleted,
}: {
  refreshKey: number;
  onDeleted?: () => void;
}) {
  const [docs, setDocs] = useState<DocumentDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summarizeTarget, setSummarizeTarget] = useState<DocumentDto | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await listDocuments();
      setDocs(res.documents ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    load();
  }, [refreshKey, load]);

  useEffect(() => {
    const hasInProgress = docs.some((d) => d.status === 'pending' || d.status === 'processing');
    if (!hasInProgress) return;
    const id = setInterval(load, 2000);
    return () => clearInterval(id);
  }, [docs, load]);

  async function handleDelete(id: string) {
    if (!confirm('Удалить документ?')) return;
    try {
      await deleteDocument(id);
      onDeleted?.();
    } catch (e) {
      alert('Ошибка: ' + (e instanceof Error ? e.message : String(e)));
    }
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
      {error && <div className="p-4 text-sm text-red-600">Ошибка: {error}</div>}
      {loading && docs.length === 0 ? (
        <div className="p-8 text-center text-gray-500">Загрузка…</div>
      ) : docs.length === 0 ? (
        <div className="p-8 text-center text-gray-500">Нет документов. Загрузите первый.</div>
      ) : (
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr className="text-left text-gray-600">
              <th className="px-4 py-2 font-medium">Название</th>
              <th className="px-4 py-2 font-medium w-32">Статус</th>
              <th className="px-4 py-2 font-medium w-24">Размер</th>
              <th className="px-4 py-2 font-medium w-40"></th>
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => {
              const s = STATUS[d.status] ?? STATUS.unknown;
              return (
                <tr key={d.id} className="border-b border-gray-100 last:border-0">
                  <td className="px-4 py-2">
                    <div className="font-medium text-gray-900">{d.title}</div>
                    <div className="text-xs text-gray-500">{d.content_type}</div>
                    {d.error_message && (
                      <div className="text-xs text-red-600 mt-1">{d.error_message}</div>
                    )}
                  </td>
                  <td className="px-4 py-2">
                    <span className={`inline-block px-2 py-0.5 rounded text-xs ${s.cls}`}>
                      {s.text}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-gray-600">{formatBytes(d.size_bytes)}</td>
                  <td className="px-4 py-2 text-right whitespace-nowrap">
                    {d.status === 'ready' && (
                      <button
                        onClick={() => setSummarizeTarget(d)}
                        className="text-blue-600 hover:text-blue-700 text-xs mr-3"
                      >
                        Сводка
                      </button>
                    )}
                    <button
                      onClick={() => handleDelete(d.id)}
                      className="text-red-600 hover:text-red-700 text-xs"
                    >
                      Удалить
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      {summarizeTarget && (
        <SummarizeModal
          documentId={summarizeTarget.id}
          documentTitle={summarizeTarget.title}
          onClose={() => setSummarizeTarget(null)}
        />
      )}
    </div>
  );
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}