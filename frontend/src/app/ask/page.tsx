'use client';

import { useState, FormEvent } from 'react';
import { AuthGuard } from '@/components/AuthGuard';
import { ask, AskResponseDto } from '@/lib/api';

interface Answer extends AskResponseDto {
  question: string;
}

export default function AskPage() {
  const [question, setQuestion] = useState('');
  const [topK, setTopK] = useState(5);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question;
    setLoading(true);
    setError(null);
    try {
      const res = await ask(q, topK);
      setAnswers((prev) => [{ question: q, ...res }, ...prev]);
      setQuestion('');
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthGuard>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900 mb-2">RAG — вопросы по документам</h1>
          <p className="text-sm text-gray-600">
            Модель отвечает только на основе загруженных документов и приводит источники.
          </p>
        </div>
        <form onSubmit={handleAsk} className="bg-white rounded-lg border border-gray-200 p-4 flex gap-3">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Поиск"
            className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="px-3 py-2 border border-gray-300 rounded-md bg-white"
          >
            {[3, 5, 10].map((n) => (
              <option key={n} value={n}>{n} фрагментов</option>
            ))}
          </select>
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Думаю…' : 'Спросить'}
          </button>
        </form>
        {error && <div className="text-sm text-red-600">Ошибка: {error}</div>}
        {answers.map((a, i) => (
          <div key={i} className="bg-white rounded-lg border border-gray-200 p-4 space-y-3">
            <div className="text-sm text-gray-600">
              Вопрос: <span className="text-gray-900 font-medium">{a.question}</span>
            </div>
            {a.has_answer ? (
              <p className="whitespace-pre-wrap text-gray-800 text-sm">{a.answer}</p>
            ) : (
              <div className="text-gray-500 italic text-sm">
                {a.answer || 'В документах не найдено информации'}
              </div>
            )}
            {a.sources.length > 0 && (
              <details className="text-sm">
                <summary className="cursor-pointer text-gray-600 hover:text-gray-900">
                  Источники ({a.sources.length})
                </summary>
                <div className="mt-2 space-y-2">
                  {a.sources.map((s) => (
                    <div key={s.chunk_id} className="bg-gray-50 rounded p-3 text-xs">
                      <div className="font-medium text-gray-700 mb-1">
                        {s.document_title} — стр. {s.page || '—'}, чанк {s.chunk_index}
                      </div>
                      <div className="text-gray-600 whitespace-pre-wrap">{s.quote}</div>
                    </div>
                  ))}
                </div>
              </details>
            )}
            <div className="text-xs text-gray-400">
              {a.model} · {a.duration_ms} ms
            </div>
          </div>
        ))}
      </div>
    </AuthGuard>
  );
}