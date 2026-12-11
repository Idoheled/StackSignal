-- Materialize narrow flags, not article bodies. Each policy/cohort lookup runs
-- at most once per article and bootstrap lookup only applies to unreviewed rows.
create or replace function public.ss_review_coverage() returns jsonb
language sql stable security definer set search_path='' as $$
 with flags as materialized (
  select a.review_state,
   jsonb_typeof(a.reference_meta->'evaluation')='object' as evaluated,
   ss_private.reviewed_article(a.reference_meta,coalesce((p.value->>'min_score')::int,55)) as reviewed,
   case when ss_private.reviewed_article(a.reference_meta,coalesce((p.value->>'min_score')::int,55))
    then ss_private.repo_admitted(a.url,a.reference_meta,p.value) else false end as admitted,
   case when a.reference_meta->>'evaluation' is null then not ss_private.gemini_new_link(a.url) else false end as bootstrap_pending,
   a.reference_meta->'evaluation'->>'evaluator'='assistant' as assistant_reviewed
  from public.ss_articles a cross join public.ss_settings p
  where p.key='profile' and a.deleted_at is null
 )
 select jsonb_build_object('total',count(*),'evaluated',count(*) filter(where evaluated),
  'approved',count(*) filter(where reviewed and admitted),
  'rejected',0,'insufficient',0,'discarded',coalesce((select (value->>'discarded')::bigint from public.ss_settings where key='link_retention'),0),
  'repository_blocked',count(*) filter(where reviewed and not admitted),
  'pending',count(*) filter(where review_state in('awaiting_input','awaiting_evaluation')),
  'failed',count(*) filter(where review_state in('retry_wait','needs_attention')),
  'missing_public_input',count(*) filter(where review_state='awaiting_input'),
  'bootstrap_pending',count(*) filter(where bootstrap_pending),
  'assistant_reviewed',count(*) filter(where assistant_reviewed),
  'states',coalesce((select jsonb_object_agg(review_state,n) from(select review_state,count(*) n from public.ss_articles where deleted_at is null group by 1)s),'{}'::jsonb),
  'checked_at',now()) from flags;
$$;

-- Evaluate the release identity once per prerelease, instead of once for each
-- configured source. Stable releases do not need a source-permission lookup.
create or replace function ss_private.release_channel_allowed(link text,meta jsonb) returns boolean
language plpgsql stable set search_path='' as $$
declare project text;
begin
 if not(coalesce(meta->>'prerelease','false')='true' or coalesce(ss_private.release_tag(link,meta),'') ~* '(?:^|[0-9._-])(?:alpha|beta|rc|ec|preview|pre|dev|nightly|canary)(?:[._-]?[0-9]+)?(?:[._+-]|$)') then
  return true;
 end if;
 project:=ss_private.release_project(link,'Release',meta);
 return exists(select 1 from public.ss_sources s where s.include_prereleases and
  (s.id::text=meta->>'source_id'
   or (s.type='github' and project='github:'||lower(split_part(s.url,'/',5)||'/'||split_part(s.url,'/',6)))
   or (s.type='openshift' and link ~ '^https://amd64\.ocp\.releases\.ci\.openshift\.org/releasestream/' and split_part(link,'/',5)=split_part(s.url,'/',7))));
end;$$;

revoke all on function public.ss_review_coverage() from public,anon,authenticated;
grant execute on function public.ss_review_coverage() to service_role;
revoke all on function ss_private.release_channel_allowed(text,jsonb) from public,anon,authenticated,service_role;
