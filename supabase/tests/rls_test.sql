-- T-21.1 / T-18.7 row-level security (docs/28 §10 threats). Run: supabase test db
-- Patient P lists caregivers C and C2; S is a stranger. Everything rolls back at the end.
begin;
select plan(34);
select ok(has_table_privilege('authenticated','public.profiles','INSERT')
    and has_table_privilege('authenticated','public.push_tokens','UPDATE'), 'profile and token upserts');
select ok(has_table_privilege('service_role','public.profiles','SELECT')
    and has_table_privilege('service_role','public.contacts','SELECT')
    and has_table_privilege('service_role','public.push_tokens','DELETE'), 'relay lookup and cleanup');
select ok(has_column_privilege('service_role','public.alerts','relay_status','UPDATE')
    and has_table_privilege('service_role','public.alert_deliveries','INSERT'), 'relay claim and receipt');
select ok(not has_table_privilege('anon','public.push_tokens','SELECT')
    and not has_table_privilege('anon','public.profiles','SELECT'), 'no anonymous profile or push access');

insert into auth.users (id, phone, aud, role) values
    ('00000000-0000-0000-0000-00000000000a', '919999000001', 'authenticated', 'authenticated'),
    ('00000000-0000-0000-0000-00000000000c', '919999000002', 'authenticated', 'authenticated'),
    ('00000000-0000-0000-0000-0000000000c2', '919999000004', 'authenticated', 'authenticated'),
    ('00000000-0000-0000-0000-00000000000f', '919999000003', 'authenticated', 'authenticated');

create function pg_temp.login(uid text, phone text) returns void language sql as $$
    select set_config('request.jwt.claims',
        json_build_object('sub', uid, 'phone', phone, 'role', 'authenticated')::text, true);
$$;
grant execute on function pg_temp.login(text, text) to authenticated, anon;

-- Patient --------------------------------------------------------------------------------------
set local role authenticated;
select pg_temp.login('00000000-0000-0000-0000-00000000000a', '919999000001');
insert into public.profiles (id, role, display_name) values (auth.uid(), 'patient', 'Asha');
insert into public.contacts (patient_id, contact_name, contact_phone) values
    (auth.uid(), 'Ravi', '919999000002'), (auth.uid(), 'Meena', '919999000004');
insert into public.alerts (id, patient_id, sign, started_at, lat, lon, accuracy_m, location_at, countdown_result)
    values ('aaaaaaaa-0000-0000-0000-000000000001', auth.uid(), 'no_pulse', now() - interval '30 s',
            12.97, 77.59, 15, now(), 'no_answer');
select is((select count(*) from public.contacts)::int, 2, 'patient sees own contacts');
select is((select patient_name from public.contacts limit 1), 'Asha', 'contact row carries the patient name');
select is((select count(*) from public.alerts)::int, 1, 'patient sees own alert');
select throws_ok($$ insert into public.alerts (id, patient_id, sign, started_at, countdown_result)
    values (gen_random_uuid(), '00000000-0000-0000-0000-00000000000f', 'fall', now(), 'no_answer') $$,
    '42501', null, 'patient cannot write an alert for someone else');
select throws_ok($$ insert into public.alerts (id, patient_id, sign, started_at, countdown_result, relay_status)
    values (gen_random_uuid(), auth.uid(), 'fall', now(), 'no_answer', 'sent') $$,
    '42501', null, 'patient cannot set the relay status');
select throws_ok($$ update public.contacts set accepted = true $$,
    '42501', null, 'patient cannot accept on the contact''s behalf');
select throws_ok($$ insert into public.contacts (patient_id, contact_name, contact_phone)
    values (auth.uid(), 'Me', '919999000001') $$, '23514', null, 'patient cannot add themselves');
select is(public.respond_to_alert('aaaaaaaa-0000-0000-0000-000000000001'), null,
    'patient cannot answer I''m on it for themselves');

-- Stranger -------------------------------------------------------------------------------------
select pg_temp.login('00000000-0000-0000-0000-00000000000f', '919999000003');
select is((select count(*) from public.contacts)::int, 0, 'stranger sees no contacts');
select is((select count(*) from public.alerts)::int, 0, 'stranger sees no alerts');
select is((select count(*) from public.profiles)::int, 0, 'stranger sees no profiles');
select is(public.set_contact_link((select id from public.contacts limit 1), true), false,
    'stranger cannot accept a row');
select is(public.respond_to_alert('aaaaaaaa-0000-0000-0000-000000000001'), null,
    'stranger cannot respond to an alert');
select is(public.resolve_alert('aaaaaaaa-0000-0000-0000-000000000001'), false,
    'stranger cannot resolve an alert');

-- Caregiver before and after accepting ----------------------------------------------------------
select pg_temp.login('00000000-0000-0000-0000-00000000000c', '919999000002');
insert into public.profiles (id, role, display_name) values (auth.uid(), 'caregiver', 'Ravi');
select is((select count(*) from public.contacts)::int, 1, 'caregiver sees only the row naming them');
select is((select count(*) from public.alerts)::int, 0, 'no alerts before accepting');
select is(public.set_contact_link((select id from public.contacts), true), true, 'caregiver accepts');
select is((select count(*) from public.alerts)::int, 1, 'alerts visible after accepting');
select is((select count(*) from public.profiles)::int, 1, 'caregiver still sees only own profile');
select is(public.respond_to_alert('aaaaaaaa-0000-0000-0000-000000000001'), 'Ravi', 'I''m on it recorded');

select pg_temp.login('00000000-0000-0000-0000-0000000000c2', '919999000004');
select is(public.set_contact_link((select id from public.contacts), true), true, 'second caregiver accepts');
select is(public.respond_to_alert('aaaaaaaa-0000-0000-0000-000000000001'), 'Ravi',
    'second caregiver sees who is already on it');

-- Back to the patient --------------------------------------------------------------------------
select pg_temp.login('00000000-0000-0000-0000-00000000000a', '919999000001');
select is((select responder_name from public.alerts), 'Ravi', 'patient sees who responded');
select is((select count(*) from public.contacts where accepted)::int, 2, 'patient sees both accepted');
select throws_ok($$ insert into public.alerts (id, patient_id, sign, started_at, countdown_result)
    select gen_random_uuid(), auth.uid(), 'fall', now(), 'no_answer' from generate_series(1, 10) $$,
    '23514', null, 'more than 10 alerts an hour is refused');

-- Anonymous key alone ---------------------------------------------------------------------------
reset role;
set local role anon;
select pg_temp.login('', '');
select throws_ok($$ select count(*) from public.alerts $$, '42501', null, 'anon cannot read alerts');

-- Retention (docs/28 §9.1): alerts kept 2 years, daily summaries 365 days ------------------------
reset role;
insert into public.alerts (id, patient_id, sign, started_at, sent_at, countdown_result) values
    ('aaaaaaaa-0000-0000-0000-0000000000a1', '00000000-0000-0000-0000-00000000000c', 'fall',
     now() - interval '3 years', now() - interval '3 years', 'no_answer'),
    ('aaaaaaaa-0000-0000-0000-0000000000a2', '00000000-0000-0000-0000-00000000000c', 'fall',
     now() - interval '1 year', now() - interval '1 year', 'no_answer');
-- The insert trigger stamps sent_at with the server time, so backdate the rows afterwards.
update public.alerts set sent_at = started_at
    where id in ('aaaaaaaa-0000-0000-0000-0000000000a1', 'aaaaaaaa-0000-0000-0000-0000000000a2');
insert into public.daily_summaries (owner_id, day) values
    ('00000000-0000-0000-0000-00000000000c', current_date - 400),
    ('00000000-0000-0000-0000-00000000000c', current_date - 10);
select public.apply_retention();
select is((select count(*) from public.alerts where id in ('aaaaaaaa-0000-0000-0000-0000000000a1',
                                                          'aaaaaaaa-0000-0000-0000-0000000000a2'))::int,
          1, 'retention deletes only alerts older than 2 years');
select is((select count(*) from public.daily_summaries
           where owner_id = '00000000-0000-0000-0000-00000000000c')::int,
          1, 'retention deletes only summaries older than 365 days');
set local role authenticated;
select pg_temp.login('00000000-0000-0000-0000-00000000000c', '919999000002');
select throws_ok($$ select public.apply_retention() $$, '42501', null, 'users cannot run retention');

-- Delete my data --------------------------------------------------------------------------------
reset role;
set local role authenticated;
select pg_temp.login('00000000-0000-0000-0000-00000000000a', '919999000001');
select public.delete_my_data();
reset role;
select is((select count(*) from public.alerts where patient_id = '00000000-0000-0000-0000-00000000000a')::int
          + (select count(*) from public.contacts where patient_id = '00000000-0000-0000-0000-00000000000a')::int,
          0, 'delete my data removes the patient''s alerts and contacts');

select * from finish();
rollback;
