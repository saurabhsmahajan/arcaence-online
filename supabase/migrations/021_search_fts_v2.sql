-- 021: full-text search for the v2 knowledge, behind the same guarded door. Synthetic data only.
-- Postgres turns each clause's search_text into a list of normalised words (a tsvector) and
-- keeps it up to date by itself. The door reads the company from the signed login, never from
-- the caller, and returns nothing if there is no company (fail closed).

alter table chunks_v2
  add column if not exists search_tsv tsvector
  generated always as (to_tsvector('english', search_text)) stored;

create index if not exists chunks_v2_search_tsv_idx on chunks_v2 using gin (search_tsv);

create or replace function public.search_fts_v2(
  question text,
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
  -- plainto_tsquery keeps the useful words and joins them with AND. A casual question rarely
  -- has every word in one clause, so we switch the joins to OR and let the ranking sort it out.
  with q as (
    select nullif(replace(plainto_tsquery('english', question)::text, '&', '|'), '')::tsquery as tsq
  )
  select c.tenant_id, c.stable_id, c.doc_id, c.clause_id, d.status, c.content,
         ts_rank(c.search_tsv, q.tsq)::double precision as score
  from chunks_v2 c
  join documents_v2 d on d.tenant_id = c.tenant_id and d.doc_id = c.doc_id
  cross join q
  where c.tenant_id = nullif(
          nullif(current_setting('request.jwt.claims', true), '')::jsonb
            -> 'app_metadata' ->> 'tenant_id', '')
    and d.status = 'approved'
    and c.search_tsv @@ q.tsq
  order by score desc, d.authority_rank
  limit least(greatest(match_count, 1), 50)
$$;

revoke all on function public.search_fts_v2(text, int) from public, anon;
grant execute on function public.search_fts_v2(text, int) to authenticated, service_role;