-- Fresh hosted projects can start without PostgREST table grants. Keep the
-- existing column restrictions for contacts, alerts and delivery logs intact.
revoke all on public.profiles, public.devices, public.daily_summaries, public.push_tokens
    from anon, authenticated;
grant select, insert, update on public.profiles to authenticated;
grant select, insert, update, delete on public.devices, public.daily_summaries, public.push_tokens
    to authenticated;
grant execute on function public.my_phone() to authenticated;

-- Server-only relay operations used in heartguard.online.services.SupabaseStore.
grant select on public.profiles, public.contacts, public.alerts, public.push_tokens to service_role;
grant update (relay_status, relay_claimed_at) on public.alerts to service_role;
grant delete on public.push_tokens to service_role;
grant insert on public.alert_deliveries to service_role;
notify pgrst, 'reload schema';
