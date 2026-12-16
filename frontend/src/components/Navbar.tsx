'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useAuth } from './KeycloakProvider';

const links = [
  { href: '/documents', label: 'Документы' },
  { href: '/search', label: 'Поиск' },
  { href: '/ask', label: 'RAG' },
];

export function Navbar() {
  const { ready, authenticated, email, name, logout } = useAuth();
  const pathname = usePathname();

  return (
    <nav className="bg-white border-b border-gray-200">
      <div className="max-w-6xl mx-auto px-6 h-14 flex items-center justify-between">
        <div className="flex items-center gap-6">
          <Link href="/" className="font-semibold text-gray-900">DocuMind</Link>
          {authenticated &&
            links.map((l) => (
              <Link
                key={l.href}
                href={l.href}
                className={`text-sm ${
                  pathname.startsWith(l.href)
                    ? 'text-blue-600 font-medium'
                    : 'text-gray-600 hover:text-gray-900'
                }`}
              >
                {l.label}
              </Link>
            ))}
        </div>
        <div className="flex items-center gap-4 text-sm">
          {ready && authenticated && (
            <>
              <span className="text-gray-600">{name ?? email}</span>
              <button onClick={logout} className="text-gray-600 hover:text-gray-900">
                Выйти
              </button>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}