-- Tighten TRADEVISION AI API grants and optimize ownership policies.
begin;
revoke all privileges on all tables in schema public from anon;
grant select on public.market_assets, public.market_candles, public.engine_registry to authenticated;
alter function public.set_updated_at() set search_path = pg_catalog, public;
revoke all on function public.set_updated_at() from public, anon, authenticated;
revoke all on function public.persist_backtest_result(jsonb,jsonb) from anon;

drop policy if exists "owners manage strategies" on public.strategies;
create policy "owners manage strategies" on public.strategies for all to authenticated
using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
drop policy if exists "owners manage backtest runs" on public.backtest_runs;
create policy "owners manage backtest runs" on public.backtest_runs for all to authenticated
using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

drop policy if exists "owners read backtest trades" on public.backtest_trades;
create policy "owners read backtest trades" on public.backtest_trades for select to authenticated
using (exists (select 1 from public.backtest_runs r where r.id = run_id and r.owner_id = (select auth.uid())));
drop policy if exists "owners insert backtest trades" on public.backtest_trades;
create policy "owners insert backtest trades" on public.backtest_trades for insert to authenticated
with check (exists (select 1 from public.backtest_runs r where r.id = run_id and r.owner_id = (select auth.uid())));
drop policy if exists "owners update backtest trades" on public.backtest_trades;
create policy "owners update backtest trades" on public.backtest_trades for update to authenticated
using (exists (select 1 from public.backtest_runs r where r.id = run_id and r.owner_id = (select auth.uid())))
with check (exists (select 1 from public.backtest_runs r where r.id = run_id and r.owner_id = (select auth.uid())));
drop policy if exists "owners delete backtest trades" on public.backtest_trades;
create policy "owners delete backtest trades" on public.backtest_trades for delete to authenticated
using (exists (select 1 from public.backtest_runs r where r.id = run_id and r.owner_id = (select auth.uid())));

drop policy if exists "owners manage portfolios" on public.paper_portfolios;
create policy "owners manage portfolios" on public.paper_portfolios for all to authenticated
using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
drop policy if exists "owners manage orders" on public.paper_orders;
create policy "owners manage orders" on public.paper_orders for all to authenticated
using ((select auth.uid()) = owner_id)
with check ((select auth.uid()) = owner_id and exists (select 1 from public.paper_portfolios p where p.id = portfolio_id and p.owner_id = (select auth.uid())));
drop policy if exists "owners manage positions" on public.paper_positions;
create policy "owners manage positions" on public.paper_positions for all to authenticated
using ((select auth.uid()) = owner_id)
with check ((select auth.uid()) = owner_id and exists (select 1 from public.paper_portfolios p where p.id = portfolio_id and p.owner_id = (select auth.uid())));
drop policy if exists "owners manage ai analysis" on public.ai_analysis;
create policy "owners manage ai analysis" on public.ai_analysis for all to authenticated
using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
drop policy if exists "owners read strategy versions" on public.strategy_versions;
create policy "owners read strategy versions" on public.strategy_versions for select to authenticated
using (exists (select 1 from public.strategies s where s.id = strategy_id and s.owner_id = (select auth.uid())));
drop policy if exists "owners insert strategy versions" on public.strategy_versions;
create policy "owners insert strategy versions" on public.strategy_versions for insert to authenticated
with check (exists (select 1 from public.strategies s where s.id = strategy_id and s.owner_id = (select auth.uid())));
drop policy if exists "owners read engine events" on public.engine_events;
create policy "owners read engine events" on public.engine_events for select to authenticated
using (owner_id = (select auth.uid()));

create index if not exists strategies_owner_id_idx on public.strategies(owner_id);
create index if not exists backtest_runs_strategy_id_idx on public.backtest_runs(strategy_id);
create index if not exists ai_analysis_asset_id_idx on public.ai_analysis(asset_id);
create index if not exists paper_orders_asset_id_idx on public.paper_orders(asset_id);
create index if not exists paper_positions_asset_id_idx on public.paper_positions(asset_id);
create index if not exists paper_positions_owner_id_idx on public.paper_positions(owner_id);
create index if not exists engine_events_owner_id_idx on public.engine_events(owner_id);
commit;
