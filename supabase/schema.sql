-- 솔밭공원역 맛집 LIST · Supabase 스키마
-- 💡 쉽게 말해: 후기·메모·추가 가게·사다리 결과를 담는 표 4개와,
--    "본인 후기만 고칠 수 있게" 지켜 주는 저장 함수들입니다.
-- 사용법: Supabase 대시보드 → SQL Editor → 이 파일 전체를 붙여 넣고 Run (여러 번 실행해도 안전)

create table if not exists public.reviews (uid text primary key, body jsonb not null, updated_at timestamptz default now());
create table if not exists public.review_keys (uid text primary key, secret text not null);  -- 기기별 비밀값(공개 안 됨)
create table if not exists public.ext (pid text primary key, body jsonb not null, updated_at timestamptz default now());
create table if not exists public.places (id text primary key, body jsonb not null, created_at timestamptz default now());
create table if not exists public.ladder (id text primary key, body jsonb not null, updated_at timestamptz default now());

-- 보안 규칙(RLS): 누구나 읽기만 가능, 직접 쓰기는 금지 → 쓰기는 아래 함수로만
alter table public.reviews enable row level security;
alter table public.review_keys enable row level security;   -- 정책 없음 = 아무도 못 읽음
alter table public.ext enable row level security;
alter table public.places enable row level security;
alter table public.ladder enable row level security;

drop policy if exists "read reviews" on public.reviews;
create policy "read reviews" on public.reviews for select using (true);
drop policy if exists "read ext" on public.ext;
create policy "read ext" on public.ext for select using (true);
drop policy if exists "read places" on public.places;
create policy "read places" on public.places for select using (true);
drop policy if exists "read ladder" on public.ladder;
create policy "read ladder" on public.ladder for select using (true);

-- 후기 저장: 처음 저장한 기기의 비밀값과 같아야만 덮어쓸 수 있음
create or replace function public.save_review(p_uid text, p_secret text, p_body jsonb)
returns void language plpgsql security definer set search_path = public as $$
declare s text;
begin
  if p_uid !~ '^[A-Za-z0-9-]{8,40}$' or length(p_secret) < 16 or length(p_secret) > 80 then raise exception 'bad id'; end if;
  if jsonb_typeof(p_body) <> 'object' or octet_length(p_body::text) > 60000 then raise exception 'bad body'; end if;
  select secret into s from review_keys where uid = p_uid;
  if s is null then insert into review_keys(uid, secret) values (p_uid, p_secret);
  elsif s <> p_secret then raise exception 'not owner'; end if;
  insert into reviews(uid, body, updated_at) values (p_uid, p_body, now())
    on conflict (uid) do update set body = excluded.body, updated_at = now();
end $$;

create or replace function public.save_ext(p_pid text, p_body jsonb)
returns void language plpgsql security definer set search_path = public as $$
begin
  if length(p_pid) > 40 or jsonb_typeof(p_body) <> 'object' or octet_length(p_body::text) > 300 then raise exception 'bad input'; end if;
  insert into ext(pid, body, updated_at) values (p_pid, p_body, now())
    on conflict (pid) do update set body = excluded.body, updated_at = now();
end $$;

create or replace function public.add_place(p_id text, p_body jsonb)
returns void language plpgsql security definer set search_path = public as $$
begin
  if p_id !~ '^p[a-z0-9]{4,20}$' or jsonb_typeof(p_body) <> 'object' or octet_length(p_body::text) > 600 then raise exception 'bad input'; end if;
  if (select count(*) from places) >= 300 then raise exception 'too many'; end if;
  insert into places(id, body) values (p_id, p_body) on conflict (id) do nothing;
end $$;

create or replace function public.save_ladder(p_body jsonb)
returns void language plpgsql security definer set search_path = public as $$
begin
  if jsonb_typeof(p_body) <> 'object' or octet_length(p_body::text) > 4000 then raise exception 'bad input'; end if;
  insert into ladder(id, body, updated_at) values ('last', p_body, now())
    on conflict (id) do update set body = excluded.body, updated_at = now();
end $$;

revoke all on public.review_keys from anon, authenticated;
revoke insert, update, delete on public.reviews, public.ext, public.places, public.ladder from anon, authenticated;
revoke all on function public.save_review(text, text, jsonb), public.save_ext(text, jsonb), public.add_place(text, jsonb), public.save_ladder(jsonb) from public;
grant execute on function public.save_review(text, text, jsonb), public.save_ext(text, jsonb), public.add_place(text, jsonb), public.save_ladder(jsonb) to anon, authenticated;
grant select on public.reviews, public.ext, public.places, public.ladder to anon, authenticated;
