-- T-18.7: hand each new alert to the Render relay, which pushes it to linked caregivers by FCM
-- (docs/28 §7, §9.2). The alert is stored first; the relay is called after the insert and again
-- every minute until it answers, because the free Render plan sleeps when idle.
--
-- Two Vault secrets set it up (docs/30, step 5); until both exist alerts wait as 'pending':
--   heartguard_relay_url     https://<render-app>.onrender.com/api/iot/alerts/relay
--   heartguard_relay_secret  the same random value as HEARTGUARD_RELAY_SECRET on Render
--
-- The call is signed: X-HeartGuard-Signature = sha256=HMAC(secret, "<timestamp>.<alert id>").
-- The body carries the alert id only; the relay reads everything else with the service key.

create extension if not exists pg_net with schema extensions;
create extension if not exists pg_cron;

create or replace function public.relay_alert(alert uuid) returns void
language plpgsql security definer
set search_path = ''
as $$
declare
    url    text := (select decrypted_secret from vault.decrypted_secrets where name = 'heartguard_relay_url');
    secret text := (select decrypted_secret from vault.decrypted_secrets where name = 'heartguard_relay_secret');
    ts     text := extract(epoch from now())::bigint::text;
begin
    if url is null or secret is null then
        return;
    end if;
    update public.alerts set relay_attempts = relay_attempts + 1 where id = alert;
    perform net.http_post(
        url := url,
        body := jsonb_build_object('alert_id', alert),
        headers := jsonb_build_object(
            'Content-Type', 'application/json',
            'X-HeartGuard-Timestamp', ts,
            'X-HeartGuard-Signature',
            'sha256=' || encode(extensions.hmac(ts || '.' || alert::text, secret, 'sha256'), 'hex')
        ),
        timeout_milliseconds := 60000
    );
end $$;

create or replace function public.alerts_after_insert() returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
    perform public.relay_alert(new.id);
    return null;
end $$;
create trigger alerts_after_insert after insert on public.alerts
    for each row execute function public.alerts_after_insert();

-- Every minute: free alerts a crashed relay left 'sending', give up after a day or 30 tries,
-- and call the relay again for the rest. The relay claims an alert before sending, so a retry
-- that overlaps a slow first call sends nothing twice.
create or replace function public.relay_retry() returns void
language plpgsql security definer
set search_path = ''
as $$
declare
    r record;
begin
    update public.alerts set relay_status = 'pending'
     where relay_status = 'sending' and relay_claimed_at < now() - interval '5 minutes';
    update public.alerts set relay_status = 'failed'
     where relay_status = 'pending' and (relay_attempts >= 30 or sent_at < now() - interval '1 day');
    for r in select id from public.alerts
              where relay_status = 'pending' and sent_at < now() - interval '45 seconds'
              order by sent_at limit 20
    loop
        perform public.relay_alert(r.id);
    end loop;
end $$;

-- Retention (docs/28 §9.1, tunable): alerts 2 years, summaries 1 year.
create or replace function public.apply_retention() returns void
language sql security definer
set search_path = ''
as $$
    delete from public.alerts where sent_at < now() - interval '2 years';
    delete from public.daily_summaries where day < current_date - 365;
$$;

revoke execute on function public.relay_alert(uuid), public.relay_retry(), public.apply_retention()
    from public, anon, authenticated;

select cron.schedule('heartguard-relay-retry', '* * * * *', 'select public.relay_retry()');
select cron.schedule('heartguard-retention', '17 3 * * *', 'select public.apply_retention()');
