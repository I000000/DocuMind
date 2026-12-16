'use client';

import { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import { initKeycloak, getKeycloak, logout as kcLogout } from '@/lib/keycloak';

interface AuthContextType {
  ready: boolean;
  authenticated: boolean;
  email?: string;
  name?: string;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function KeycloakProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [email, setEmail] = useState<string>();
  const [name, setName] = useState<string>();

  useEffect(() => {
    initKeycloak().then((ok) => {
      setAuthenticated(ok);
      if (ok) {
        const kc = getKeycloak();
        const parsed = kc.tokenParsed as Record<string, unknown> | undefined;
        if (parsed) {
          setEmail(parsed.email as string | undefined);
          setName((parsed.name ?? parsed.preferred_username) as string | undefined);
        }
      }
      setReady(true);
    });
  }, []);

  return (
    <AuthContext.Provider value={{ ready, authenticated, email, name, logout: kcLogout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be inside KeycloakProvider');
  return ctx;
}