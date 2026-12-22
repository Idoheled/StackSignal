-- Reuse the original eligibility, priority and 500-row bound. A memo is
-- written only after a successful negative immediate-review decision.
create function public.ss_review_window(policy_version text)
returns jsonb language sql stable security invoker set search_path = ''
as $window$
 with cfg as materialized (
   select value as profile from public.ss_settings where key='profile'
 ), candidates as materialized (
   select x.row_data,x.ord,
     'review-memo:v1:' || encode(sha256(convert_to(
       jsonb_build_array(policy_version,cfg.profile,x.row_data)::text,'UTF8'
     )),'hex') as memo
   from cfg cross join lateral jsonb_array_elements(public.ss_internal_review_candidates(500))
     with ordinality as x(row_data,ord)
 )
 select jsonb_build_object('profile',cfg.profile,'rows',coalesce((
   select jsonb_agg(c.row_data || jsonb_build_object('review_memo',c.memo) order by c.ord)
   from candidates c
   where (c.row_data->>'discovered_at')::timestamptz <= now()-interval '23 hours 59 minutes'
      or not exists (select 1 from public.ss_limits l
                     where l.key=c.memo and l.expires_at>now())
 ),'[]'::jsonb))
 from cfg
$window$;
revoke execute on function public.ss_review_window(text) from public,anon,authenticated;
grant execute on function public.ss_review_window(text) to service_role;
