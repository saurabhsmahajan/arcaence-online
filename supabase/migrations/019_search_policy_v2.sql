-- 019: search_policy_v2(), the guarded door for the v2 knowledge. Synthetic data only.
-- The company comes from the signed login (app_metadata.tenant_id), never from the caller.
-- No company in the token means no rows (fail closed).

create or replace function public.search_policy_v2(
  query_embedding vector(384),
  match_count int default 8
)
returns table (
  tenant_id text,
  stable_id text,
  doc_id text,
  clause_id text,
  status text,
  content text,
  score double precision
)
language sql
stable
security definer
set search_path = public
as $$
  select c.tenant_id, c.stable_id, c.doc_id, c.clause_id, d.status, c.content,
         1 - (c.embedding <=> query_embedding) as score
  from chunks_v2 c
  join documents_v2 d on d.tenant_id = c.tenant_id and d.doc_id = c.doc_id
  where c.tenant_id = nullif(
          nullif(current_setting('request.jwt.claims', true), '')::jsonb
            -> 'app_metadata' ->> 'tenant_id', '')
    and d.status = 'approved'
  order by c.embedding <=> query_embedding, d.authority_rank
  limit least(greatest(match_count, 1), 50)
$$;

revoke all on function public.search_policy_v2(vector, int) from public, anon;
grant execute on function public.search_policy_v2(vector, int) to authenticated, service_role;