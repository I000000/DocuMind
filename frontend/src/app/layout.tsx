import type { Metadata } from 'next';
import './globals.css';
import { KeycloakProvider } from '@/components/KeycloakProvider';
import { Navbar } from '@/components/Navbar';

export const metadata: Metadata = {
  title: 'DocuMind',
  description: 'Document management with RAG',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body className="min-h-screen bg-gray-50">
        <KeycloakProvider>
          <Navbar />
          <main className="max-w-6xl mx-auto p-6">{children}</main>
        </KeycloakProvider>
      </body>
    </html>
  );
}