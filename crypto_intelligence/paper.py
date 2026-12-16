import json, os
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, date
from pathlib import Path

@dataclass
class Position:
    symbol: str
    side: str
    qty: float
    entry: float
    stop: float
    target: float
    risk: float
    opened: str
    status: str = 'OPEN'
    exit: float | None = None
    pnl: float | None = None
    closed: str | None = None

class PaperBroker:
    def __init__(self, equity=1000, risk=.02, max_positions=2, aggregate=.03, daily_loss=.05, fee=.0005, slippage=.0005, state_path=None):
        self.start=float(equity); self.equity=float(equity); self.risk=risk; self.max_positions=max_positions
        self.aggregate=aggregate; self.daily_loss=daily_loss; self.fee=fee; self.slippage=slippage
        self.state_path=Path(state_path or os.getenv('TV_CRYPTO_PAPER_STATE', str(Path(__file__).resolve().parent.parent / 'data' / 'crypto_paper_state.json')))
        self.state_path.parent.mkdir(parents=True,exist_ok=True)
        self.positions=[]; self.day=date.today(); self.day_pnl=0.0; self._load()
    def _load(self):
        if not self.state_path.exists(): return
        try:
            data=json.loads(self.state_path.read_text(encoding='utf-8'))
            self.start=float(data.get('initial_equity',self.start))
            self.positions=[Position(**p) for p in data.get('positions',[])]
            self.equity=self.start+sum(p.pnl or 0 for p in self.positions if p.status=='CLOSED')
            self.day_pnl=sum(p.pnl or 0 for p in self.positions if p.status=='CLOSED' and p.closed and p.closed[:10]==date.today().isoformat())
        except (OSError,ValueError,TypeError,KeyError) as exc:
            raise RuntimeError(f'No se pudo recuperar el libro paper {self.state_path}: {exc}') from exc
    def _persist(self):
        payload={'initial_equity':self.start,'updated_at':datetime.now(timezone.utc).isoformat(),'positions':[asdict(p) for p in self.positions]}
        temp=self.state_path.with_suffix(self.state_path.suffix+'.tmp')
        temp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        temp.replace(self.state_path)
    def open(self,s):
        if date.today()!=self.day: self.day=date.today(); self.day_pnl=0.0
        if sum(p.status=='OPEN' for p in self.positions)>=self.max_positions: return False
        if any(p.symbol==s['symbol'] and p.status=='OPEN' for p in self.positions): return False
        if self.day_pnl<=-self.start*self.daily_loss: return False
        dist=abs(s['entry']-s['stop']); used=sum(p.risk for p in self.positions if p.status=='OPEN')
        budget=min(self.equity*self.risk,self.start*self.aggregate-used)
        if dist<=0 or budget<=0: return False
        qty=budget/dist; entry=s['entry']*(1+self.slippage if s['side']=='LONG' else 1-self.slippage)
        self.positions.append(Position(s['symbol'],s['side'],qty,entry,s['stop'],s['target1'],budget,datetime.now(timezone.utc).isoformat()))
        self._persist(); return True
    def mark(self,symbol,price):
        out=[]
        for p in self.positions:
            if p.status!='OPEN' or p.symbol!=symbol: continue
            stop_hit=price<=p.stop if p.side=='LONG' else price>=p.stop
            target_hit=price>=p.target if p.side=='LONG' else price<=p.target
            if stop_hit or target_hit:
                px=p.stop if stop_hit else p.target; px*=1-self.slippage if p.side=='LONG' else 1+self.slippage
                gross=(px-p.entry)*p.qty*(1 if p.side=='LONG' else -1); fees=(p.entry+px)*p.qty*self.fee
                p.pnl=gross-fees; p.exit=px; p.closed=datetime.now(timezone.utc).isoformat(); p.status='CLOSED'
                self.equity+=p.pnl; self.day_pnl+=p.pnl
                out.append({**asdict(p),'reason':'STOP' if stop_hit else 'TARGET'})
        if out: self._persist()
        return out
    def snapshot(self):
        done=[p for p in self.positions if p.status=='CLOSED']; wins=[p.pnl for p in done if p.pnl>0]; losses=[p.pnl for p in done if p.pnl<0]
        return {'equity':self.equity,'open':[asdict(p) for p in self.positions if p.status=='OPEN'],'closed':[asdict(p) for p in done],'trades':len(done),'win_rate':100*len(wins)/len(done) if done else None,'profit_factor':sum(wins)/abs(sum(losses)) if losses else None,'net_pnl':sum(p.pnl or 0 for p in done),'daily_pnl':self.day_pnl}
