-- 022: company_chunks_v2(), a guarded door that lists the asking company's own approved clauses.
-- Some searches (BM25) run in Python, not in the database, so Python needs the clause text.
-- This hands over only the caller's own company, read from the signed login, never from the
-- caller. No company in the token means no rows (fail closed). Synthetic data only.

create or replace function public.company_chunks_v2()
returns table (
  tenant_id text,
  stable_id text,
  search_text text
)
language sql
stable
security definer
set search_path = public
as $$
  select c.tenant_id, c.stable_id, c.search_text
  from chunks_v2 c
  join documents_v2 d on d.tenant_id = c.tenant_id and d.doc_id = c.doc_id
  where c.tenant_id = nullif(
          nullif(current_setting('request.jwt.claims', true), '')::jsonb
            -> 'app_metadata' ->> 'tenant_id', '')
    and d.status = 'approved'
  order by c.stable_id
$$;

revoke all on function public.company_chunks_v2() from public, anon;
grant execute on function public.company_chunks_v2() to authenticated, service_role;