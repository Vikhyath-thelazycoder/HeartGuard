-- T-21.1: HeartGuard online tables with row-level security (docs/28 §9.1, §10).
--
-- Only daily summaries and alerts go online; raw 1 Hz readings stay on the phone.
-- The app holds the anon key only, so every table has RLS on and every write a user may make
-- is either a policy-checked insert or a SECURITY DEFINER function below.

create extension if not exists pgcrypto with schema extensions;

-- Phone numbers are stored as digits only, country code first (e.g. 919876543210), the same
-- form Supabase Auth keeps in auth.users.phone and the JWT "phone" claim.
create or replace function public.my_phone() returns text
language sql stable
set search_path = ''
as $$ select regexp_replace(coalesce(auth.jwt() ->> 'phone', ''), '\D', '', 'g') $$;

-- ---------------------------------------------------------------------------------------------
-- profiles: own row only
create table public.profiles (
    id                  uuid primary key references auth.users (id) on delete cascade,
    role                text not null check (role in ('patient', 'caregiver')),
    display_name        text not null check (char_length(display_name) between 1 and 60),
    consent_online_at   timestamptz,   -- patient: online storage of summaries and alerts
    consent_sharing_at  timestamptz,   -- patient: alerts shared with contacts
    created_at          timestamptz not null default now()
);
alter table public.profiles enable row level security;
create policy profiles_own on public.profiles
    for all to authenticated
    using (id = (select auth.uid())) with check (id = (select auth.uid()));

-- ---------------------------------------------------------------------------------------------
-- devices: owner only
create table public.devices (
    id          uuid primary key default gen_random_uuid(),
    owner_id    uuid not null references auth.users (id) on delete cascade,
    device_id   text not null check (char_length(device_id) between 1 and 64),
    token_hash  text not null check (char_length(token_hash) between 16 and 128),
    paired_at   timestamptz not null default now(),
    unique (owner_id, device_id)
);
alter table public.devices enable row level security;
create policy devices_own on public.devices
    for all to authenticated
    using (owner_id = (select auth.uid())) with check (owner_id = (select auth.uid()));

-- ---------------------------------------------------------------------------------------------
-- contacts: the patient lists phone numbers; the person with that number sees the row and may
-- accept it, which links them as a caregiver. Nothing is shared before both have agreed.
create table public.contacts (
    id             uuid primary key default gen_random_uuid(),
    patient_id     uuid not null references auth.users (id) on delete cascade,
    patient_name   text not null default '',
    contact_name   text not null check (char_length(contact_name) between 1 and 60),
    contact_phone  text not null check (contact_phone ~ '^[1-9][0-9]{7,14}$'),
    caregiver_id   uuid references auth.users (id) on delete set null,
    accepted       boolean not null default false,
    accepted_at    timestamptz,
    created_at     timestamptz not null default now(),
    unique (patient_id, contact_phone)
);
create index contacts_phone_idx on public.contacts (contact_phone);
create index contacts_caregiver_idx on public.contacts (caregiver_id) where accepted;
alter table public.contacts enable row level security;

-- The patient manages their own list but cannot mark a row accepted themselves.
revoke all on public.contacts from anon, authenticated;
grant select, delete on public.contacts to authenticated;
grant insert (patient_id, contact_name, contact_phone) on public.contacts to authenticated;
grant update (contact_name) on public.contacts to authenticated;

create policy contacts_patient on public.contacts
    for all to authenticated
    using (patient_id = (select auth.uid())) with check (patient_id = (select auth.uid()));
create policy contacts_named_caregiver on public.contacts
    for select to authenticated
    using (contact_phone = (select public.my_phone()) and (select public.my_phone()) <> '');

create or replace function public.contacts_before_insert() returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
    if (select count(*) from public.contacts where patient_id = new.patient_id) >= 5 then
        raise exception 'at most 5 emergency contacts' using errcode = 'check_violation';
    end if;
    if new.contact_phone = public.my_phone() then
        raise exception 'you cannot add yourself' using errcode = 'check_violation';
    end if;
    new.patient_name := coalesce((select display_name from public.profiles where id = new.patient_id), '');
    new.caregiver_id := null;
    new.accepted := false;
    new.accepted_at := null;
    return new;
end $$;
create trigger contacts_before_insert before insert on public.contacts
    for each row execute function public.contacts_before_insert();

-- True when the caller is a linked, accepted caregiver of [patient].
create or replace function public.is_caregiver_of(patient uuid) returns boolean
language sql stable security definer
set search_path = ''
as $$
    select exists (
        select 1 from public.contacts c
        where c.patient_id = patient and c.caregiver_id = auth.uid() and c.accepted
    )
$$;

-- The person whose number is on [contact] accepts (true) or declines / leaves (false).
create or replace function public.set_contact_link(contact uuid, accept boolean) returns boolean
language plpgsql security definer
set search_path = ''
as $$
declare
    me text := public.my_phone();
begin
    if auth.uid() is null or me = '' then
        return false;
    end if;
    update public.contacts
       set caregiver_id = case when accept then auth.uid() end,
           accepted     = accept,
           accepted_at  = case when accept then now() end
     where id = contact and contact_phone = me;
    return found;
end $$;

-- ---------------------------------------------------------------------------------------------
-- alerts: written by the patient's phone when the countdown runs out; read by the patient and
-- linked, accepted caregivers. No vital values: the sign names which rule fired.
create table public.alerts (
    id                uuid primary key,   -- made on the phone, so a retried upload is idempotent
    patient_id        uuid not null references auth.users (id) on delete cascade,
    sign              text not null check (sign in ('fall', 'low_spo2', 'high_hr_rest', 'low_hr',
                                                    'no_pulse', 'bp_crisis', 'bp_low')),
    severity          text not null default 'danger' check (severity in ('danger')),
    started_at        timestamptz not null,
    sent_at           timestamptz not null default now(),
    lat               double precision check (lat between -90 and 90),
    lon               double precision check (lon between -180 and 180),
    accuracy_m        real check (accuracy_m >= 0),
    location_at       timestamptz,
    countdown_result  text not null check (countdown_result in ('no_answer', 'more_severe')),
    is_test           boolean not null default false,  -- demo-mode alert, pushed marked TEST
    responder_id      uuid references auth.users (id) on delete set null,
    responder_name    text,
    responded_at      timestamptz,
    resolved_at       timestamptz,
    relay_status      text not null default 'pending'
                      check (relay_status in ('pending', 'sending', 'sent', 'suppressed',
                                              'no_contacts', 'failed')),
    relay_attempts    int not null default 0,
    relay_claimed_at  timestamptz,
    check ((lat is null) = (lon is null))
);
create index alerts_patient_idx on public.alerts (patient_id, sent_at desc);
create index alerts_pending_idx on public.alerts (sent_at) where relay_status in ('pending', 'sending');
alter table public.alerts enable row level security;

revoke all on public.alerts from anon, authenticated;
grant select on public.alerts to authenticated;
grant insert (id, patient_id, sign, started_at, lat, lon, accuracy_m, location_at, countdown_result,
              is_test)
    on public.alerts to authenticated;

create policy alerts_patient_insert on public.alerts
    for insert to authenticated
    with check (patient_id = (select auth.uid()));
create policy alerts_read on public.alerts
    for select to authenticated
    using (patient_id = (select auth.uid()) or public.is_caregiver_of(patient_id));

-- A phone that misbehaves cannot flood caregivers: at most 10 alerts an hour per patient.
create or replace function public.alerts_before_insert() returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
    if (select count(*) from public.alerts
         where patient_id = new.patient_id and sent_at > now() - interval '1 hour') >= 10 then
        raise exception 'alert rate limit' using errcode = 'check_violation';
    end if;
    new.sent_at := now();
    if new.started_at > now() + interval '5 minutes' then
        new.started_at := now();
    end if;
    return new;
end $$;
create trigger alerts_before_insert before insert on public.alerts
    for each row execute function public.alerts_before_insert();

-- "I'm on it": the first linked caregiver to answer is recorded; everyone sees who it was.
-- Returns the responder's name (the caller's, or whoever answered first).
create or replace function public.respond_to_alert(alert uuid) returns text
language plpgsql security definer
set search_path = ''
as $$
declare
    who text;
begin
    update public.alerts a
       set responder_id   = auth.uid(),
           responder_name = coalesce((select display_name from public.profiles where id = auth.uid()), 'A contact'),
           responded_at   = now()
     where a.id = alert and a.responder_id is null and public.is_caregiver_of(a.patient_id);
    select responder_name into who from public.alerts a
     where a.id = alert and (a.patient_id = auth.uid() or public.is_caregiver_of(a.patient_id));
    return who;
end $$;

-- The patient or a linked caregiver marks the alert resolved.
create or replace function public.resolve_alert(alert uuid) returns boolean
language plpgsql security definer
set search_path = ''
as $$
begin
    update public.alerts a
       set resolved_at = coalesce(a.resolved_at, now())
     where a.id = alert and (a.patient_id = auth.uid() or public.is_caregiver_of(a.patient_id));
    return found;
end $$;

-- ---------------------------------------------------------------------------------------------
-- push_tokens: each signed-in phone's FCM token, read only by the relay (service role).
create table public.push_tokens (
    user_id     uuid not null references auth.users (id) on delete cascade,
    token       text not null check (char_length(token) between 20 and 4096),
    updated_at  timestamptz not null default now(),
    primary key (user_id, token)
);
alter table public.push_tokens enable row level security;
create policy push_tokens_own on public.push_tokens
    for all to authenticated
    using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

-- alert_deliveries: one row per caregiver per relay. Status and error code only, never vitals.
create table public.alert_deliveries (
    id            bigint generated always as identity primary key,
    alert_id      uuid not null references public.alerts (id) on delete cascade,
    caregiver_id  uuid references auth.users (id) on delete set null,
    status        text not null check (status in ('sent', 'failed', 'no_token')),
    error         text check (char_length(error) <= 64),
    at            timestamptz not null default now()
);
create index alert_deliveries_alert_idx on public.alert_deliveries (alert_id);
alter table public.alert_deliveries enable row level security;
revoke all on public.alert_deliveries from anon, authenticated;
grant select on public.alert_deliveries to authenticated;
create policy alert_deliveries_read on public.alert_deliveries
    for select to authenticated
    using (exists (select 1 from public.alerts a where a.id = alert_id
                   and (a.patient_id = (select auth.uid()) or public.is_caregiver_of(a.patient_id))));

-- ---------------------------------------------------------------------------------------------
-- daily_summaries: owner only (P19 uses them for the multi-year risk).
create table public.daily_summaries (
    owner_id         uuid not null references auth.users (id) on delete cascade,
    day              date not null,
    resting_hr_mean  real check (resting_hr_mean between 20 and 250),
    spo2_min         real check (spo2_min between 50 and 100),
    spo2_mean        real check (spo2_mean between 50 and 100),
    wear_hours       real check (wear_hours between 0 and 24),
    ecg_results      jsonb not null default '[]'::jsonb,
    primary key (owner_id, day)
);
alter table public.daily_summaries enable row level security;
create policy daily_summaries_own on public.daily_summaries
    for all to authenticated
    using (owner_id = (select auth.uid())) with check (owner_id = (select auth.uid()));

-- ---------------------------------------------------------------------------------------------
-- Delete my data: removes the account; every row above goes with it (on delete cascade), and the
-- person is unlinked from any patient they were a caregiver for.
create or replace function public.delete_my_data() returns void
language plpgsql security definer
set search_path = ''
as $$
begin
    if auth.uid() is null then
        raise exception 'not signed in';
    end if;
    update public.contacts set accepted = false, accepted_at = null where caregiver_id = auth.uid();
    delete from auth.users where id = auth.uid();
end $$;

-- Functions are callable by signed-in users only.
revoke execute on function public.set_contact_link(uuid, boolean), public.respond_to_alert(uuid),
    public.resolve_alert(uuid), public.delete_my_data(), public.is_caregiver_of(uuid)
    from public, anon;
grant execute on function public.set_contact_link(uuid, boolean), public.respond_to_alert(uuid),
    public.resolve_alert(uuid), public.delete_my_data(), public.is_caregiver_of(uuid)
    to authenticated;

-- Keep the patient's name on their contact rows in step with their profile.
create or replace function public.profiles_sync_name() returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
    update public.contacts set patient_name = new.display_name where patient_id = new.id;
    return new;
end $$;
create trigger profiles_sync_name after insert or update of display_name on public.profiles
    for each row execute function public.profiles_sync_name();
