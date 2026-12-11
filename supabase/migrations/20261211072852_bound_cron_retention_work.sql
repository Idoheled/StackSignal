-- The hosted jobs already delete their own completed records after seven days.
-- Keep that policy, but perform its unindexed scan at most once per hour/job.
-- This invoker-only helper does not grant access to the managed cron schema.
create function ss_private.prune_cron_history(job_name text) returns bigint
language plpgsql volatile security invoker set search_path='' as $$
declare target_job bigint; removed bigint;
begin
 if job_name is null or job_name not in('stacksignal-collector','stacksignal-evaluator','stacksignal-internal-review') then
  raise exception 'Unsupported history cleanup job';
 end if;
 select jobid into target_job from cron.job where jobname=job_name and username=current_user;
 if target_job is null then return 0;end if;
 if not coalesce(public.ss_take_budget('cron-history:'||job_name,1,3600),false) then return 0;end if;
 delete from cron.job_run_details where jobid=target_job and end_time<now()-interval '7 days';
 get diagnostics removed = row_count;
 return removed;
end;$$;
revoke all on function ss_private.prune_cron_history(text) from public,anon,authenticated,service_role;
