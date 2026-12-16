'use client';

import { useState } from 'react';
import { AuthGuard } from '@/components/AuthGuard';
import { UploadForm } from '@/components/UploadForm';
import { DocumentList } from '@/components/DocumentList';

export default function DocumentsPage() {
  const [refreshKey, setRefreshKey] = useState(0);
  return (
    <AuthGuard>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900 mb-2">Документы</h1>
          <p className="text-sm text-gray-600">
            Загрузите PDF, DOCX или TXT — документ будет обработан и доступен для поиска.
          </p>
        </div>
        <UploadForm onUploaded={() => setRefreshKey((k) => k + 1)} />
        <DocumentList refreshKey={refreshKey} onDeleted={() => setRefreshKey((k) => k + 1)} />
      </div>
    </AuthGuard>
  );
}