'use client';

import Keycloak from 'keycloak-js';

let keycloakInstance: Keycloak | null = null;
let initPromise: Promise<boolean> | null = null;
let authenticated = false;

export function getKeycloak(): Keycloak {
  if (!keycloakInstance) {
    keycloakInstance = new Keycloak({
      url: process.env.NEXT_PUBLIC_KEYCLOAK_URL!,
      realm: process.env.NEXT_PUBLIC_KEYCLOAK_REALM!,
      clientId: process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID!,
    });
  }
  return keycloakInstance;
}

export async function initKeycloak(): Promise<boolean> {
  if (initPromise) return initPromise;
  const kc = getKeycloak();
  initPromise = kc
    .init({
      onLoad: 'login-required',
      pkceMethod: 'S256',
      checkLoginIframe: false,
    })
    .then((ok) => {
      authenticated = ok;
      return ok;
    });
  return initPromise;
}

export async function getToken(): Promise<string | null> {
  const kc = getKeycloak();
  if (!authenticated || !kc.authenticated) return null;
  try {
    await kc.updateToken(30);
    return kc.token ?? null;
  } catch {
    kc.login();
    return null;
  }
}

export function isAuthenticated(): boolean {
  return authenticated;
}

export function logout(): void {
  getKeycloak().logout({ redirectUri: window.location.origin });
}