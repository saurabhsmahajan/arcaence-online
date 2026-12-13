-- 018: version 2 knowledge tables. Version 1 tables are not touched. Synthetic data only.
-- Every document and chunk carries its company (tenant). Closed to the API roles:
-- row level security is on and there are no policies yet, so access is denied by default.

create table documents_v2 (
  tenant_id       text not null check (tenant_id in ('arcaence','bluelantern','quillharbor')),
  doc_id          text not null,
  title           text not null,
  filename        text not null,
  source_type     text not null check (source_type in
                    ('official','superseded','email','meeting_notes','draft','spreadsheet','scan','photo','statute')),
  file_format     text not null,
  version         text,
  status          text not null check (status in ('approved','superseded','draft','informal')),
  authority_rank  int  not null,
  effective_date  date,
  created_at      timestamptz not null default now(),
  primary key (tenant_id, doc_id)
);

create table chunks_v2 (
  stable_id     text primary key,
  tenant_id     text not null,
  doc_id        text not null,
  clause_id     text,
  section_ref   text,
  page          int,
  is_ocr        boolean not null default false,
  entity_ids    text[] not null default '{}',
  content       text not null,       -- what we show and cite
  context       text not null,       -- where the chunk comes from
  search_text   text not null,       -- what we embed and search
  content_hash  text not null,
  embedding     vector(384) not null,
  created_at    timestamptz not null default now(),
  -- a chunk cannot point to another company's document
  foreign key (tenant_id, doc_id) references documents_v2 (tenant_id, doc_id) on delete cascade,
  -- and its ID must agree with its company and document
  check (starts_with(stable_id, tenant_id || ':' || doc_id || ':'))
);

create index chunks_v2_tenant_doc_idx on chunks_v2 (tenant_id, doc_id);

alter table documents_v2 enable row level security;
alter table chunks_v2    enable row level security;
revoke all on documents_v2, chunks_v2 from anon, authenticated;
