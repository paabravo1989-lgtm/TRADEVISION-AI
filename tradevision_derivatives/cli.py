import argparse, json
from .service import DerivativesService

def main():
    p=argparse.ArgumentParser(description='TradeVision Derivatives Intelligence')
    p.add_argument('--symbol',default='BTC')
    p.add_argument('--universe',action='store_true')
    a=p.parse_args()
    svc=DerivativesService()
    result=svc.refresh_universe() if a.universe else svc.refresh_symbol(a.symbol)
    print(json.dumps(result,indent=2,ensure_ascii=False,default=str))

if __name__=='__main__': main()
