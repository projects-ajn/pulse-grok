import asyncio, time

async def run_model(name: str) -> str:
    await asyncio.sleep(1)        # stands in for "waiting on Snowflake"
    return name

async def main() -> None:
    models = ("stg_orders", "stg_customers", "stg_payments")
    t = time.perf_counter()
    for m in models:
        await run_model(m)                         # one at a time: ~3s
    print(f"sequential {time.perf_counter() - t:.1f}s")
    t = time.perf_counter()
    await asyncio.gather(*(run_model(m) for m in models))   # all waiting together: ~1s
    print(f"gather     {time.perf_counter() - t:.1f}s")

asyncio.run(main())
