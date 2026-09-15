drop policy if exists "read own conversations" on public.conversations;
drop policy if exists "manage own conversations" on public.conversations;
drop policy if exists "backend can create conversations" on public.conversations;
drop policy if exists "backend can update conversations" on public.conversations;

create policy "read own conversations"
on public.conversations for select
using (auth.uid() = user_id);

create policy "backend can create conversations"
on public.conversations for insert
with check (auth.uid() = user_id);

create policy "backend can update conversations"
on public.conversations for update
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "read own messages" on public.messages;
drop policy if exists "create own messages" on public.messages;
drop policy if exists "backend can create messages" on public.messages;
drop policy if exists "backend can update messages" on public.messages;

create policy "read own messages"
on public.messages for select
using (auth.uid() = user_id);

create policy "backend can create messages"
on public.messages for insert
with check (auth.uid() = user_id);

create policy "backend can update messages"
on public.messages for update
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "read own documents" on public.documents;
drop policy if exists "manage own documents" on public.documents;
drop policy if exists "Users can read their documents" on public.documents;
drop policy if exists "Users can manage their documents" on public.documents;
drop policy if exists "backend can create documents" on public.documents;
drop policy if exists "backend can update documents" on public.documents;

create policy "read own documents"
on public.documents for select
using (auth.uid() = user_id);

create policy "backend can create documents"
on public.documents for insert
with check (auth.uid() = user_id);

create policy "backend can update documents"
on public.documents for update
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists "read own chunks" on public.document_chunks;
drop policy if exists "manage own chunks" on public.document_chunks;
drop policy if exists "Users can read their document chunks" on public.document_chunks;
drop policy if exists "Users can manage their document chunks" on public.document_chunks;
drop policy if exists "backend can create chunks" on public.document_chunks;
drop policy if exists "backend can update chunks" on public.document_chunks;

create policy "read own chunks"
on public.document_chunks for select
using (auth.uid() = user_id);

create policy "backend can create chunks"
on public.document_chunks for insert
with check (auth.uid() = user_id);

create policy "backend can update chunks"
on public.document_chunks for update
using (auth.uid() = user_id)
with check (auth.uid() = user_id);
