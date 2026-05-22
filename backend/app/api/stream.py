"""研究任务 NDJSON 流式进度推送（避免 SSE 被代理缓冲）。"""



from __future__ import annotations



import asyncio

import json

import logging

from collections.abc import AsyncGenerator

from concurrent.futures import ThreadPoolExecutor



from starlette.responses import StreamingResponse



from app.crew.pipeline import run_research_pipeline

from app.models.schemas import AgentStep, ResearchRequest



logger = logging.getLogger(__name__)



_pipeline_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="research-pipeline")





def _encode_event(payload: dict) -> bytes:

    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")





def _schedule_step(

    loop: asyncio.AbstractEventLoop,

    event_queue: asyncio.Queue,

    step: AgentStep,

) -> None:

    fut = asyncio.run_coroutine_threadsafe(

        event_queue.put({"event": "step", "data": step.model_dump()}),

        loop,

    )



    def _on_done(f: asyncio.Future) -> None:

        exc = f.exception()

        if exc is not None:

            logger.error("推送进度事件失败: %s", exc)



    fut.add_done_callback(_on_done)





def _run_pipeline_job(

    direction: str,

    max_papers: int | None,

    loop: asyncio.AbstractEventLoop,

    event_queue: asyncio.Queue,

) -> None:

    def on_step(step: AgentStep) -> None:

        _schedule_step(loop, event_queue, step)



    print(f"[research] 流水线线程已启动: {direction[:60]!r}", flush=True)

    logger.info("研究流水线开始: direction=%r", direction[:80])



    try:

        result = run_research_pipeline(direction, max_papers, on_step=on_step)

        asyncio.run_coroutine_threadsafe(

            event_queue.put(

                {"event": "result", "data": result.model_dump(mode="json")}

            ),

            loop,

        ).result(timeout=30)

        print(f"[research] 流水线完成: {direction[:60]!r}", flush=True)

        logger.info("研究流水线完成: direction=%r", direction[:80])

    except Exception as exc:  # noqa: BLE001

        logger.exception("研究流水线失败: %s", exc)

        print(f"[research] 流水线失败: {exc}", flush=True)

        asyncio.run_coroutine_threadsafe(

            event_queue.put({"event": "error", "data": {"detail": str(exc)}}),

            loop,

        ).result(timeout=30)

    finally:

        asyncio.run_coroutine_threadsafe(event_queue.put(None), loop).result(timeout=30)





async def research_stream_bytes(req: ResearchRequest) -> AsyncGenerator[bytes, None]:

    loop = asyncio.get_running_loop()

    event_queue: asyncio.Queue = asyncio.Queue()

    direction = req.direction.strip()



    logger.info("stream: 收到请求 direction=%r", direction[:80])

    print(f"[research] stream 请求: {direction[:60]!r}", flush=True)



    future = _pipeline_executor.submit(

        _run_pipeline_job,

        direction,

        req.max_papers,

        loop,

        event_queue,

    )



    yield _encode_event({"event": "started", "data": {"message": "任务已开始"}})



    terminal = False

    queued_notice_sent = False

    while not terminal:

        try:

            item = await asyncio.wait_for(event_queue.get(), timeout=2.0)

        except asyncio.TimeoutError:

            if (

                not queued_notice_sent

                and not future.done()

                and not future.running()

            ):

                queued_notice_sent = True

                logger.info("stream: 任务在队列中等待")

                yield _encode_event(

                    {

                        "event": "step",

                        "data": {

                            "agent": "系统",

                            "status": "running",

                            "message": "正在等待上一轮研究任务结束…",

                        },

                    }

                )

            yield _encode_event({"event": "ping", "data": {}})

            if future.done() and event_queue.empty():

                exc = future.exception()

                detail = str(exc) if exc is not None else "任务异常结束"

                logger.error("stream: 流水线异常结束: %s", detail)

                yield _encode_event({"event": "error", "data": {"detail": detail}})

                break

            continue



        if item is None:

            break



        yield _encode_event(item)



        if item.get("event") in ("result", "error"):

            terminal = True



    try:

        future.result(timeout=7200)

    except Exception as exc:  # noqa: BLE001

        logger.warning("等待流水线线程结束: %s", exc)





def research_stream_response(req: ResearchRequest) -> StreamingResponse:

    return StreamingResponse(

        research_stream_bytes(req),

        media_type="application/x-ndjson",

        headers={

            "Cache-Control": "no-cache, no-transform",

            "Connection": "close",

            "X-Accel-Buffering": "no",

        },

    )


