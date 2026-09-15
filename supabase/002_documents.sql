create table if not exists documents (
  id uuid primary key default uuid_generate_v4(),
  user_id uuid not null references auth.users(id) on delete cascade,
  filename text not null,
  mime_type text,
  size_bytes integer not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists document_chunks (
  id uuid primary key default uuid_generate_v4(),
  document_id uuid not null references documents(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  chunk_index integer not null,
  content text not null,
  created_at timestamptz not null default now(),
  unique(document_id, chunk_index)
);

alter table documents enable row level security;
alter table document_chunks enable row level security;

drop policy if exists "Users can read their documents" on documents;
create policy "Users can read their documents" on documents for select using (auth.uid() = user_id);

drop policy if exists "Users can manage their documents" on documents;
create policy "Users can manage their documents" on documents for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "Users can read their document chunks" on document_chunks;
create policy "Users can read their document chunks" on document_chunks for select using (auth.uid() = user_id);

drop policy if exists "Users can manage their document chunks" on document_chunks;
create policy "Users can manage their document chunks" on document_chunks for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create index if not exists idx_documents_user_id on documents(user_id);
create index if not exists idx_document_chunks_user_id on document_chunks(user_id);
create index if not exists idx_document_chunks_document_id on document_chunks(document_id);
