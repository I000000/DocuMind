'use client';

import { getToken } from './keycloak';

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8081';

async function authHeaders(json = true): Promise<Record<string, string>> {
  const token = await getToken();
  const headers: Record<string, string> = {};
  if (json) headers['Content-Type'] = 'application/json';
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { headers: await authHeaders() });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json();
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    method: 'POST',
    headers: await authHeaders(),
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json();
}

export async function apiPostMultipart<T>(path: string, formData: FormData): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    method: 'POST',
    headers: await authHeaders(false),
    body: formData,
  });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json();
}

export async function apiDelete(path: string): Promise<void> {
  const res = await fetch(`${API_URL}${path}`, {
    method: 'DELETE',
    headers: await authHeaders(),
  });
  if (!res.ok && res.status !== 204) throw new Error(`${res.status}: ${await res.text()}`);
}

// ---------- Domain types ----------

export interface DocumentDto {
  id: string;
  title: string;
  content_type: string;
  size_bytes: number;
  status: 'pending' | 'processing' | 'ready' | 'failed' | 'unknown';
  error_message?: string;
  created_at?: string;
  updated_at?: string;
}

export interface SearchResultDto {
  chunk_id: string;
  document_id: string;
  document_title: string;
  chunk_index: number;
  page: number;
  content: string;
  rerank_score: number;
  vec_score: number;
}

export interface SourceDto {
  chunk_id: string;
  document_id: string;
  document_title: string;
  chunk_index: number;
  page: number;
  quote: string;
}

export interface AskResponseDto {
  answer: string;
  sources: SourceDto[];
  has_answer: boolean;
  model: string;
  duration_ms: number;
}

export interface SummarizeResponseDto {
  summary: string;
  key_points: string[];
  model: string;
  duration_ms: number;
}

// ---------- API calls ----------

export function listDocuments(pageSize = 20) {
  return apiGet<{ documents: DocumentDto[]; total_count: number }>(
    `/api/v1/documents?page_size=${pageSize}`,
  );
}

export function deleteDocument(id: string) {
  return apiDelete(`/api/v1/documents/${id}`);
}

export function uploadDocument(file: File) {
  const fd = new FormData();
  fd.append('file', file);
  return apiPostMultipart<{ document_id: string; status: string }>('/api/v1/documents', fd);
}

export function search(query: string, topK = 5, documentIds?: string[]) {
  return apiPost<{ results: SearchResultDto[]; total_found: number }>('/api/v1/search', {
    query,
    top_k: topK,
    document_ids: documentIds,
  });
}

export function ask(question: string, topK = 5, documentIds?: string[]) {
  return apiPost<AskResponseDto>('/api/v1/ask', {
    question,
    top_k: topK,
    document_ids: documentIds,
  });
}

export function summarize(documentId: string, maxPoints = 5) {
  return apiPost<SummarizeResponseDto>('/api/v1/summarize', {
    document_id: documentId,
    max_points: maxPoints,
  });
}