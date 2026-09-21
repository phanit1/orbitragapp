export const API_BASE = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000/api' : '/api');

type ApiEnvelope<T> = { success: boolean; data?: T; error?: { code?: string; message?: string; request_id?: string; details?: unknown } };

function parseResponseError(response: Response, fallback: string) {
  return response.text().then((text) => {
    try {
      const payload = JSON.parse(text) as ApiEnvelope<unknown> & { detail?: string; message?: string };
      const error = payload.error;
      const context = [error?.code, error?.request_id ? `request ${error.request_id}` : undefined].filter(Boolean).join(', ');
      return `${error?.message || payload.detail || payload.message || fallback}${context ? ` (${context})` : ''}`;
    } catch { return text || fallback; }
  });
}

async function responseData<T>(response: Response, fallback: string): Promise<T> {
  if (!response.ok) throw new Error(await parseResponseError(response, fallback));
  const payload = await response.json() as ApiEnvelope<T>;
  if (!payload.success) throw new Error(payload.error?.message || fallback);
  return payload.data as T;
}

function getToken(): string | null {
  return localStorage.getItem('access_token');
}

export async function api<T>(path:string, init:RequestInit = {}):Promise<T>{
  const token = getToken();
  if (!token) throw new Error('Not authenticated');
  const headers = {'Content-Type':'application/json', ...(init.headers || {}), Authorization: `Bearer ${token}`};
  const response = await fetch(API_BASE + path, {...init, headers});
  return responseData<T>(response, 'Request failed');
}

export async function uploadDocument<T>(file: File): Promise<T> {
  const token = getToken();
  if (!token) throw new Error('Not authenticated');
  const form = new FormData(); form.append('file', file);
  const response = await fetch(API_BASE + '/documents', {method:'POST', headers:{Authorization:`Bearer ${token}`}, body:form});
  return responseData<T>(response, 'Upload failed');
}
