import { supabase } from './supabase';
const base = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

async function signOutExpiredSession(): Promise<void> {
  try {
    await supabase.auth.signOut();
  } catch (error) {
    console.warn('Unable to sign out expired session', error);
  }
}

async function parseResponseError(response: Response, fallback: string) {
  const payload = await response.json().catch(() => ({ detail: fallback }));
  const message = typeof payload?.detail === 'string' ? payload.detail : (typeof payload?.message === 'string' ? payload.message : fallback);
  if (response.status === 401 || payload?.code === '42501' || /row-level security policy|session has expired|jwt has expired/i.test(message)) {
    await signOutExpiredSession();
    return 'Your session expired. Please sign in again.';
  }
  return payload.detail || payload.message || fallback;
}

export async function api<T>(path:string, init:RequestInit = {}):Promise<T>{
  const {data:{session}} = await supabase.auth.getSession();
  if (!session?.access_token) {
    await signOutExpiredSession();
    throw new Error('Your session expired. Please sign in again.');
  }
  const response = await fetch(base + path,{...init,headers:{'Content-Type':'application/json',...(init.headers||{}),Authorization:`Bearer ${session.access_token}`}});
  if(!response.ok) throw new Error(await parseResponseError(response, 'Request failed'));
  return response.json();
}
export async function uploadDocument<T>(file: File): Promise<T> {
  const {data:{session}} = await supabase.auth.getSession();
  if (!session?.access_token) {
    await signOutExpiredSession();
    throw new Error('Your session expired. Please sign in again.');
  }
  const form = new FormData(); form.append('file', file);
  const response = await fetch(base + '/documents', {method:'POST', headers:{Authorization:`Bearer ${session.access_token}`}, body:form});
  if(!response.ok) throw new Error(await parseResponseError(response, 'Upload failed'));
  return response.json();
}
