-- Run once in the SQL editor of a dedicated Supabase Free project.
-- Save the two returned passwords privately. Re-running rotates both.
begin;
create schema if not exists nusa;
revoke all on schema nusa from public, anon, authenticated;
create table if not exists nusa.snapshot (
    id smallint primary key check (id = 1),
    revision text not null check (length(revision) = 64),
    payload bytea not null check (octet_length(payload) between 1 and 33554432),
    published_at timestamptz not null default now()
);
revoke all on nusa.snapshot from public, anon, authenticated;
create temporary table nusa_credentials (login_name text, secret text);
do $setup$
declare
    account text;
    token text;
begin
    foreach account in array array['nusa_reader','nusa_writer'] loop
        token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
        if not exists (select from pg_roles where rolname = account) then
            execute format('create role %I login noinherit', account);
        end if;
        execute format('alter role %I password %L', account, token);
        insert into nusa_credentials values (account,token);
    end loop;
end
$setup$;
grant usage on schema nusa to nusa_reader,nusa_writer;
grant select on nusa.snapshot to nusa_reader,nusa_writer;
grant insert,update on nusa.snapshot to nusa_writer;
commit;
select * from nusa_credentials;
