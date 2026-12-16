'use client';

import { useState, FormEvent } from 'react';
import { AuthGuard } from '@/components/AuthGuard';
import { search, SearchResultDto } from '@/lib/api';

const SNIPPET_LEN = 300;

export default function SearchPage() {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(3);
  const [results, setResults] = useState<SearchResultDto[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    setExpanded(new Set());
    try {
      const res = await search(query, topK);
      setResults(res.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  function toggle(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  const topRerank = results && results.length > 0 ? results[0].rerank_score : 0;

  return (
    <AuthGuard>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900 mb-2">Семантический поиск</h1>
          <p className="text-sm text-gray-600">
            Ищет по смыслу, а не по словам. Возвращает релевантные фрагменты документов.
          </p>
        </div>
        <form onSubmit={handleSearch} className="bg-white rounded-lg border border-gray-200 p-4 flex gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Поиск"
            className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="px-3 py-2 border border-gray-300 rounded-md bg-white"
          >
            {[3, 5, 10].map((n) => (
              <option key={n} value={n}>Топ {n}</option>
            ))}
          </select>
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Поиск…' : 'Найти'}
          </button>
        </form>
        {error && <div className="text-sm text-red-600">Ошибка: {error}</div>}
        {results && results.length === 0 && (
          <div className="text-center text-gray-500 py-8">Ничего не найдено</div>
        )}
        {results && results.length > 0 && (
          <div className="space-y-3">
            {results.map((r, idx) => {
              const isExpanded = expanded.has(r.chunk_id);
              const isLong = r.content.length > SNIPPET_LEN;
              const text = isExpanded || !isLong
                ? r.content
                : r.content.slice(0, SNIPPET_LEN).trimEnd() + '…';
              const vecPct = Math.round(Math.max(0, Math.min(1, r.vec_score)) * 100);
              const rerankPct = topRerank > 0
                ? Math.max(0, Math.min(100, Math.round((r.rerank_score / topRerank) * 100)))
                : 0;

              return (
                <div key={r.chunk_id} className="bg-white rounded-lg border border-gray-200 p-4">
                  <div className="flex items-center justify-between mb-2 text-sm">
                    <span className="font-medium text-gray-900">
                      #{idx + 1} · {r.document_title}
                    </span>
                    <span className="text-gray-500">
                      стр. {r.page || '—'}, чанк {r.chunk_index}
                    </span>
                  </div>
                  <p className="text-gray-700 whitespace-pre-wrap text-sm">{text}</p>
                  {isLong && (
                    <button
                      onClick={() => toggle(r.chunk_id)}
                      className="text-xs text-blue-600 hover:text-blue-700 mt-1"
                    >
                      {isExpanded ? 'Свернуть' : 'Показать полностью'}
                    </button>
                  )}
                  <div className="mt-3 space-y-1">
                    <div className="flex items-center gap-2 text-xs text-gray-500">
                      <span className="w-16">Вектор</span>
                      <div className="flex-1 bg-gray-200 rounded h-1.5 max-w-[180px]">
                        <div className="bg-blue-500 h-1.5 rounded" style={{ width: `${vecPct}%` }} />
                      </div>
                      <span className="tabular-nums">{vecPct}%</span>
                    </div>
                    <div className="flex items-center gap-2 text-xs text-gray-500">
                      <span className="w-16">Rerank</span>
                      <div className="flex-1 bg-gray-200 rounded h-1.5 max-w-[180px]">
                        <div className="bg-green-500 h-1.5 rounded" style={{ width: `${rerankPct}%` }} />
                      </div>
                      <span className="tabular-nums">{r.rerank_score.toFixed(4)}</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AuthGuard>
  );
}