'use client';

import { useEffect, useState } from 'react';
import { summarize, SummarizeResponseDto } from '@/lib/api';

export function SummarizeModal({
  documentId,
  documentTitle,
  onClose,
}: {
  documentId: string;
  documentTitle: string;
  onClose: () => void;
}) {
  const [data, setData] = useState<SummarizeResponseDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    summarize(documentId, 5)
      .then((res) => { if (!cancelled) setData(res); })
      .catch((e) => { if (!cancelled) setError(e instanceof Error ? e.message : String(e)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [documentId]);

  return (
    <div
      className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
      onClick={onClose}
    >
      <div
        className="bg-white rounded-lg max-w-2xl w-full max-h-[85vh] overflow-auto p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between mb-4">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">Краткое содержание</h2>
            <p className="text-xs text-gray-500">{documentTitle}</p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-700 text-2xl leading-none"
            aria-label="Закрыть"
          >
            ×
          </button>
        </div>

        {loading && (
          <div className="text-gray-500 text-sm py-8 text-center">
            Модель читает документ…
          </div>
        )}
        {error && <div className="text-red-600 text-sm">Ошибка: {error}</div>}

        {data && (
          <div className="space-y-4">
            <div>
              <h3 className="text-xs uppercase tracking-wide text-gray-500 mb-1">Summary</h3>
              <p className="text-gray-800 text-sm whitespace-pre-wrap">{data.summary}</p>
            </div>
            {data.key_points.length > 0 && (
              <div>
                <h3 className="text-xs uppercase tracking-wide text-gray-500 mb-2">Key points</h3>
                <ul className="list-disc pl-5 space-y-1 text-sm text-gray-800">
                  {data.key_points.map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="text-xs text-gray-400 pt-2 border-t border-gray-100">
              {data.model} · {data.duration_ms} ms
            </div>
          </div>
        )}
      </div>
    </div>
  );
}