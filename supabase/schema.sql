create extension if not exists "uuid-ossp";

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null default '', role text not null default 'member' check (role in ('member','admin')),
  created_at timestamptz not null default now()
);
create table if not exists public.conversations (
  id uuid primary key default uuid_generate_v4(), user_id uuid not null references auth.users(id) on delete cascade,
  title text not null default 'New conversation', created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists public.messages (
  id uuid primary key default uuid_generate_v4(), conversation_id uuid not null references public.conversations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade, role text not null check (role in ('user','assistant')),
  content text not null, created_at timestamptz not null default now()
);
create table if not exists public.github_connections (
  user_id uuid primary key references auth.users(id) on delete cascade, github_login text not null,
  access_token text not null, scopes text, connected_at timestamptz not null default now()
);
create table if not exists public.documents (
  id uuid primary key default uuid_generate_v4(), user_id uuid not null references auth.users(id) on delete cascade,
  filename text not null, mime_type text not null, size_bytes integer not null, created_at timestamptz not null default now()
);
create table if not exists public.document_chunks (
  id uuid primary key default uuid_generate_v4(), document_id uuid not null references public.documents(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade, chunk_index integer not null,
  content text not null, created_at timestamptz not null default now(), unique(document_id, chunk_index)
);
alter table public.profiles enable row level security; alter table public.conversations enable row level security; alter table public.messages enable row level security; alter table public.github_connections enable row level security;
alter table public.documents enable row level security; alter table public.document_chunks enable row level security;
create policy "read own profile" on public.profiles for select using (auth.uid() = id);
create policy "write own profile" on public.profiles for update using (auth.uid() = id);
create policy "read own conversations" on public.conversations for select using (auth.uid() = user_id);
create policy "manage own conversations" on public.conversations for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "read own messages" on public.messages for select using (auth.uid() = user_id);
create policy "create own messages" on public.messages for insert with check (auth.uid() = user_id);
create policy "update own messages" on public.messages for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "read own github connection" on public.github_connections for select using (auth.uid() = user_id);
create policy "read own documents" on public.documents for select using (auth.uid() = user_id);
create policy "manage own documents" on public.documents for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "read own chunks" on public.document_chunks for select using (auth.uid() = user_id);
create policy "manage own chunks" on public.document_chunks for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create or replace function public.create_profile_for_user() returns trigger language plpgsql security definer set search_path = public as $$
begin insert into public.profiles (id, full_name) values (new.id, coalesce(new.raw_user_meta_data->>'full_name','')) on conflict (id) do nothing; return new; end; $$;
drop trigger if exists user_profile_created on auth.users;
create trigger user_profile_created after insert on auth.users for each row execute procedure public.create_profile_for_user();
