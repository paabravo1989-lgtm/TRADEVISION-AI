import asyncio
from fastapi import APIRouter,HTTPException
from .engine import CryptoEngine

def build_crypto_router(engine=None):
    instance=engine or CryptoEngine(); router=APIRouter(prefix="/api/crypto",tags=["crypto-intelligence"]); task=None
    @router.get("/status")
    async def status(): return instance.status()
    @router.post("/start")
    async def start():
        nonlocal task
        if task and not task.done(): return {"started":True,"message":"El scanner ya está activo."}
        task=asyncio.create_task(instance.run()); return {"started":True,"message":"Scanner paper iniciado."}
    @router.post("/stop")
    async def stop(): instance.stop(); return {"stopped":True}
    @router.post("/scan")
    async def scan():
        try: return await instance.scan_once()
        except Exception as exc: raise HTTPException(502,str(exc))
    return router,instance
