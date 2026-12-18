-- 020: company-scoped prices. v1 plans_fees is untouched. Synthetic data only.
-- The company comes from the signed login (app_metadata.tenant_id); no company means no rows.

create table plans_fees_v2 (
  tenant_id text not null check (tenant_id in ('arcaence','bluelantern','quillharbor')),
  plan      text not null,
  billing   text not null check (billing in ('monthly','annual')),
  currency  text not null check (currency in ('EUR','USD','INR')),
  price     numeric,
  note      text,
  source    text not null,
  primary key (tenant_id, plan, billing, currency),
  check (price is not null or note is not null)
);

insert into plans_fees_v2 (tenant_id, plan, billing, currency, price, note, source)
select 'arcaence', plan, billing, currency, price, note, source from plans_fees;

alter table plans_fees_v2 enable row level security;
revoke all on plans_fees_v2 from anon, authenticated;

create or replace function public.price_lookup_v2()
returns table (plan text, billing text, currency text, price numeric, note text)
language sql
stable
security definer
set search_path = public
as $$
  select p.plan, p.billing, p.currency, p.price, p.note
  from plans_fees_v2 p
  where p.tenant_id = nullif(
          nullif(current_setting('request.jwt.claims', true), '')::jsonb
            -> 'app_metadata' ->> 'tenant_id', '')
  order by p.plan, p.billing, p.currency
$$;

revoke all on function public.price_lookup_v2() from public, anon;
grant execute on function public.price_lookup_v2() to authenticated, service_role;