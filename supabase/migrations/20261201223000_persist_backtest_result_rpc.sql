-- TRADEVISION AI: persist a normalized backtest and its trades atomically.
create or replace function public.persist_backtest_result(p_run jsonb, p_trades jsonb)
returns uuid
language plpgsql
security invoker
set search_path = public
as $$
declare
  v_run_id uuid;
  v_owner_id uuid := auth.uid();
  v_trade jsonb;
begin
  if v_owner_id is null then raise exception 'Authentication required'; end if;
  if jsonb_typeof(p_run) <> 'object' then raise exception 'p_run must be a JSON object'; end if;
  if p_trades is null or jsonb_typeof(p_trades) <> 'array' then raise exception 'p_trades must be a JSON array'; end if;

  insert into public.backtest_runs (
    owner_id, strategy_id, engine_id, engine_version, strategy_version,
    dataset_id, symbol, timeframe, start_at, end_at, started_at, completed_at,
    status, initial_capital, currency, metrics, configuration, source_commit
  ) values (
    v_owner_id, nullif(p_run->>'strategy_id','')::uuid, p_run->>'engine_id',
    p_run->>'engine_version', p_run->>'strategy_version', p_run->>'dataset_id',
    p_run->>'symbol', p_run->>'timeframe',
    nullif(p_run->>'start_at','')::timestamptz, nullif(p_run->>'end_at','')::timestamptz,
    nullif(p_run->>'started_at','')::timestamptz, nullif(p_run->>'completed_at','')::timestamptz,
    coalesce(nullif(p_run->>'status',''), 'completed'),
    nullif(p_run->>'initial_capital','')::numeric, p_run->>'currency',
    coalesce(p_run->'metrics','{}'::jsonb), coalesce(p_run->'configuration','{}'::jsonb),
    p_run->>'source_commit'
  ) returning id into v_run_id;

  for v_trade in select value from jsonb_array_elements(p_trades)
  loop
    insert into public.backtest_trades (
      run_id, symbol, side, quantity, entry_at, entry_price, exit_at,
      exit_price, gross_pnl, fees, currency, metadata
    ) values (
      v_run_id, v_trade->>'symbol', v_trade->>'side',
      (v_trade->>'quantity')::numeric, (v_trade->>'entry_time')::timestamptz,
      (v_trade->>'entry_price')::numeric, nullif(v_trade->>'exit_time','')::timestamptz,
      nullif(v_trade->>'exit_price','')::numeric, nullif(v_trade->>'gross_pnl','')::numeric,
      coalesce(nullif(v_trade->>'fees','')::numeric, 0), v_trade->>'currency',
      jsonb_build_object('slippage', coalesce(v_trade->'slippage','0'::jsonb),
                         'funding', coalesce(v_trade->'funding','0'::jsonb))
    );
  end loop;
  return v_run_id;
end;
$$;
revoke all on function public.persist_backtest_result(jsonb, jsonb) from public;
grant execute on function public.persist_backtest_result(jsonb, jsonb) to authenticated;
