const base = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

function parseResponseError(response: Response, fallback: string) {
  return response.text().then((text) => {
    try { const payload = JSON.parse(text); return payload.detail || payload.message || fallback; } catch { return text || fallback; }
  });
}

function getToken(): string | null {
  return localStorage.getItem('access_token');
}

export async function api<T>(path:string, init:RequestInit = {}):Promise<T>{
  const token = getToken();
  if (!token) throw new Error('Not authenticated');
  const headers = {'Content-Type':'application/json', ...(init.headers || {}), Authorization: `Bearer ${token}`};
  const response = await fetch(base + path, {...init, headers});
  if (!response.ok) throw new Error(await parseResponseError(response, 'Request failed'));
  return response.json();
}

export async function uploadDocument<T>(file: File): Promise<T> {
  const token = getToken();
  if (!token) throw new Error('Not authenticated');
  const form = new FormData(); form.append('file', file);
  const response = await fetch(base + '/documents', {method:'POST', headers:{Authorization:`Bearer ${token}`}, body:form});
  if(!response.ok) throw new Error(await parseResponseError(response, 'Upload failed'));
  return response.json();
}
