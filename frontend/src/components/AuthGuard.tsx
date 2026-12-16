'use client';

import { ReactNode } from 'react';
import { useAuth } from './KeycloakProvider';

export function AuthGuard({ children }: { children: ReactNode }) {
  const { ready, authenticated } = useAuth();
  if (!ready) return <div className="p-8 text-center text-gray-500">Загрузка…</div>;
  if (!authenticated) return <div className="p-8 text-center text-gray-500">Редирект на Keycloak…</div>;
  return <>{children}</>;
}