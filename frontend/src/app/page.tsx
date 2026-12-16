'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/components/KeycloakProvider';

export default function Home() {
  const router = useRouter();
  const { ready, authenticated } = useAuth();

  useEffect(() => {
    if (ready && authenticated) router.replace('/documents');
  }, [ready, authenticated, router]);

  return <div className="p-8 text-center text-gray-500">Загрузка…</div>;
}