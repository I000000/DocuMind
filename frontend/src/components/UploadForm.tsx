'use client';

import { useState, DragEvent } from 'react';
import { uploadDocument } from '@/lib/api';

export function UploadForm({ onUploaded }: { onUploaded?: () => void }) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(file: File) {
    setError(null);
    setUploading(true);
    try {
      await uploadDocument(file);
      onUploaded?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setUploading(false);
    }
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file) handleFile(file);
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-6">
      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-blue-400 transition-colors"
      >
        <p className="text-gray-700 mb-2">Перетащите файл сюда или</p>
        <label className="inline-block cursor-pointer text-blue-600 hover:text-blue-700 font-medium">
          <input
            type="file"
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
            disabled={uploading}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleFile(f);
              e.target.value = '';
            }}
          />
          выберите файл
        </label>
        <p className="text-xs text-gray-500 mt-2">PDF, DOCX, TXT, MD</p>
      </div>
      {uploading && <p className="text-sm text-blue-600 mt-3">Загрузка…</p>}
      {error && <p className="text-sm text-red-600 mt-3">Ошибка: {error}</p>}
    </div>
  );
}