-- Apply the matching helper migration first. Patch only the known cleanup
-- prefix; preserve HTTP invocation, secrets, job identity, schedule and state.
-- No history is deleted by this rollout, and WhatsApp history is untouched.
do $rollout$
declare j record; pattern text; replacement text; changed text;
begin
 for j in select jobid,jobname,command from cron.job where username=current_user
  and jobname in('stacksignal-collector','stacksignal-evaluator','stacksignal-internal-review') loop
  replacement:=format('select ss_private.prune_cron_history(%L);',j.jobname);
  if left(ltrim(j.command),length(replacement))=replacement then continue;end if;
  pattern:=format('^\s*delete from cron[.]job_run_details\s+where jobid=\(select jobid from cron[.]job where jobname=%L\)\s+and end_time\s*<\s*now\(\)-interval ''7 days'';\s*',j.jobname);
  changed:=regexp_replace(j.command,pattern,replacement||E'\n','i');
  if changed=j.command then raise exception 'Unexpected cleanup command for %',j.jobname;end if;
  perform cron.alter_job(j.jobid,command:=changed);
 end loop;
end $rollout$;
