import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import {PGlite} from '@electric-sql/pglite';
import {pgcrypto} from '@electric-sql/pglite/contrib/pgcrypto';

test('I/O optimizations preserve coverage, release policy, cron dispatch and retained history',async()=>{
 const db=new PGlite({extensions:{pgcrypto}});
 try{
  await db.exec(`create role anon;create role authenticated;create role service_role bypassrls;
   create schema auth;create schema extensions;create table auth.users(id uuid primary key);
   create table auth.sessions(id uuid primary key,user_id uuid,not_after timestamptz);
   create table auth.mfa_factors(user_id uuid,factor_type text,status text);
   create function auth.uid() returns uuid language sql stable as $$select (current_setting('request.jwt.claims',true)::jsonb->>'sub')::uuid$$;
   create function auth.jwt() returns jsonb language sql stable as $$select current_setting('request.jwt.claims',true)::jsonb$$;
   grant usage on schema auth to authenticated,anon;grant execute on all functions in schema auth to authenticated,anon;`);
  const directory=new URL('../supabase/migrations/',import.meta.url);
  const migrations=(await readdir(directory)).filter(n=>n.endsWith('.sql')).sort();
  for(const name of migrations.filter(n=>n<'20261211'))await db.exec(await readFile(new URL(name,directory),'utf8'));
  for(const [signature,oldName,newName] of [
   ['public.ss_review_coverage()','public.ss_review_coverage','ss_private.previous_coverage'],
   ['ss_private.release_channel_allowed(text,jsonb)','ss_private.release_channel_allowed','ss_private.previous_channel']]){
   const definition=(await db.query('select pg_get_functiondef($1::regprocedure) definition',[signature])).rows[0].definition;
   await db.exec(definition.replace(oldName,newName));
  }
  const now=new Date().toISOString();
  const review={decision:'useful',score:85,confidence:'high',depth:'practical',evidence:'Documented public engineering evidence.',evaluated_at:now};
  const health={active:true,checked_at:now,stars:200,watchers:10,recent_releases:3,pushed_at:now,latest_release:now,license:'Apache-2.0'};
  const fixtures=[
   ['https://docs.example/approved',{evaluation:review}],
   ['https://docs.example/assistant',{evaluation:{...review,evaluator:'assistant'}}],
   ['https://docs.example/pending',{}],
   ['https://docs.example/ready',{public_evaluation_input:'Evidence '.repeat(250)}],
   ['https://docs.example/bootstrap',{}],
   ['https://docs.example/retry',{evaluation_failed_at:now,evaluation_retry_at:now,public_evaluation_input:'Evidence '.repeat(250)}],
   ['https://github.com/example/healthy',{evaluation:review,repo_health:health}],
   ['https://github.com/example/blocked',{evaluation:review,repo_health:{...health,stars:1}}],
   ['https://github.com/example/unreviewed',{repo_health:{checked_at:'malformed'}}],
   ['https://docs.example/null',{evaluation:null}],
  ];
  for(const [url,meta]of fixtures)await db.query('insert into ss_articles(url,title,reference_meta) values($1,$1,$2)',[url,JSON.stringify(meta)]);
  await db.exec("insert into ss_private.review_cohort(url) values('https://docs.example/bootstrap')");
  const source=(await db.query("insert into ss_sources(name,url,type,topic,include_prereleases,active) values('Candidate watch','https://api.github.com/repos/example/allowed/releases','github','Platforms',true,false) returning id")).rows[0].id;
  await db.query("insert into ss_sources(name,url,type,topic,include_prereleases) values('OCP candidate','https://amd64.ocp.releases.ci.openshift.org/api/v1/releasestream/5-dev/tags','openshift','Platforms',true)");
  const channels=[
   ['https://github.com/example/allowed/releases/tag/v1.0.0-rc.1',{}],
   ['https://github.com/example/blocked/releases/tag/v1.0.0-rc.1',{}],
   ['https://github.com/example/blocked/releases/tag/v1.0.0',{}],
   ['https://docs.example/preview',{prerelease:true,source_id:source}],
   ['https://docs.example/preview',{prerelease:true}],
   ['https://docs.example/release',{prerelease:false}],
   ['https://amd64.ocp.releases.ci.openshift.org/releasestream/5-dev/release/5.1.0-ec.1',{}],
   ['https://amd64.ocp.releases.ci.openshift.org/releasestream/5-stable/release/5.1.0-ec.1',{}],
   [null,null],['https://docs.example/null',null],
  ];
  for(const name of migrations.filter(n=>n>='20261211'))await db.exec(await readFile(new URL(name,directory),'utf8'));
  assert.equal((await db.query("select (ss_review_coverage()-'checked_at')=(ss_private.previous_coverage()-'checked_at') equal")).rows[0].equal,true);
  for(const [url,meta]of channels)assert.equal((await db.query('select ss_private.release_channel_allowed($1,$2) is not distinct from ss_private.previous_channel($1,$2) equal',[url,meta===null?null:JSON.stringify(meta)])).rows[0].equal,true,`${url} keeps the same channel decision`);
  await db.exec("delete from ss_settings where key='profile'");
  assert.equal((await db.query("select (ss_review_coverage()-'checked_at')=(ss_private.previous_coverage()-'checked_at') equal")).rows[0].equal,true,'missing profile retains the same states and totals');
  for(const role of ['anon','authenticated','service_role'])assert.equal((await db.query("select has_function_privilege($1,'ss_private.prune_cron_history(text)','execute') allowed",[role])).rows[0].allowed,false);

  await db.exec(`create schema cron;
   create table cron.job(jobid bigint primary key,jobname text,username text default current_user,command text,schedule text,active boolean);
   create table cron.job_run_details(runid bigint generated always as identity primary key,jobid bigint,end_time timestamptz);
   create function cron.alter_job(job_id bigint,command text) returns void language sql as $$update cron.job set command=$2 where jobid=$1$$;`);
  const setups=[['stacksignal-collector','../supabase/cron.sql'],['stacksignal-evaluator','../supabase/hosted/20261012215125_independent_evaluation.sql'],['stacksignal-internal-review','../supabase/hosted/20261012221955_internal_review_schedule.sql']];
  for(const [index,[name,path]]of setups.entries()){
   const command=(await readFile(new URL(path,import.meta.url),'utf8')).match(/\$job\$([\s\S]*?)\$job\$/)[1];
   await db.query("insert into cron.job(jobid,jobname,command,schedule,active) values($1,$2,$3,'*/5 * * * *',$4)",[index+1,name,command,index!==1]);
  }
  await db.exec("insert into cron.job(jobid,jobname,command,schedule,active) values(4,'ss-whatsapp-dispatch','unchanged WhatsApp command','* * * * *',true)");
  const before=(await db.query('select * from cron.job order by jobid')).rows;
  const rollout=await readFile(new URL('../supabase/hosted/20261211074122_bound_cron_retention_work.sql',import.meta.url),'utf8');
  await db.exec(rollout);await db.exec(rollout);
  const after=(await db.query('select * from cron.job order by jobid')).rows;
  for(let i=0;i<3;i++){
   assert.deepEqual({...after[i],command:before[i].command},before[i]);
   assert.equal(after[i].command.slice(after[i].command.indexOf('select net.http_post(')),before[i].command.slice(before[i].command.indexOf('select net.http_post(')));
  }
  assert.deepEqual(after[3],before[3]);
  await db.exec("insert into cron.job_run_details(jobid,end_time) select j,t from generate_series(1,5) j cross join unnest(array[now()-interval '8 days',now()-interval '6 days',null::timestamptz]) t");
  for(const [index,[name]]of setups.entries()){
   assert.equal(Number((await db.query('select ss_private.prune_cron_history($1) n',[name])).rows[0].n),1);
   await db.query("insert into cron.job_run_details(jobid,end_time) values($1,now()-interval '8 days')",[index+1]);
   assert.equal(Number((await db.query('select ss_private.prune_cron_history($1) n',[name])).rows[0].n),0,'repeated invocations skip cleanup');
  }
  assert.equal((await db.query('select count(*)::int n from cron.job_run_details')).rows[0].n,15,'recent, unfinished, dispatcher and orphan history survives');
  await db.exec("update ss_limits set expires_at=now()-interval '1 second' where key like 'budget:cron-history:%'");
  assert.equal(Number((await db.query("select ss_private.prune_cron_history('stacksignal-collector') n")).rows[0].n),1,'cleanup resumes after the hourly budget expires');
  await assert.rejects(db.query("select ss_private.prune_cron_history('ss-whatsapp-dispatch')"),/Unsupported/);
  await db.exec("update cron.job set command='unrecognized command' where jobid=1");
  await assert.rejects(db.exec(rollout),/Unexpected cleanup command/);
 }finally{await db.close();}
});
