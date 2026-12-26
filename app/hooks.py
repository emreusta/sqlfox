"""Agent'ların her adımında çalışan denetimler ve trace kaydı."""
import time
from dataclasses import dataclass, field, replace

from pydantic_ai import ModelRetry
from pydantic_ai.capabilities import Hooks
from pydantic_ai.messages import ModelRequest

from . import db
from .config import TOOLS_ON
from .secrets import mask

MAX_REQUESTS = 4
MAX_TOOL_ARG = 2000


@dataclass
class RunState:
    run: str
    requests: int = 0
    tools: int = 0
    started: float = 0
    masked: int = 0
    use_tools: bool = TOOLS_ON
    seen: set = field(default_factory=set)


hooks = Hooks()


@hooks.on.before_model_request
async def guard_request(ctx, rc):
    """Modele gitmeden önce gizli bilgileri maskeler ve istek sayısını sınırlar."""
    st: RunState = ctx.deps
    st.requests += 1
    if st.requests > MAX_REQUESTS:
        raise RuntimeError(f"Agent {MAX_REQUESTS} istek sınırını aştı")
    out = []
    for m in rc.messages:
        if isinstance(m, ModelRequest):
            parts = []
            for p in m.parts:
                c = getattr(p, "content", None)
                if isinstance(c, str):
                    c2, n = mask(c)
                    if n:
                        p = replace(p, content=c2)
                        if n > st.masked:
                            db.trace(st.run, "hook", "gizli_bilgi_maskelendi", detay=f"{n} değer")
                            st.masked = n
                parts.append(p)
            m = replace(m, parts=parts)
        out.append(m)
    rc.messages = out
    st.started = time.perf_counter()
    return rc


@hooks.on.after_model_request
async def trace_request(ctx, *, request_context, response):
    st: RunState = ctx.deps
    u = response.usage
    db.trace(st.run, "model", response.model_name or "", time.perf_counter() - st.started, u.input_tokens, u.output_tokens,
             ", ".join(type(p).__name__ for p in response.parts))
    return response


@hooks.on.prepare_tools
async def select_tools(ctx, tool_defs):
    """Araçlar yalnızca açıksa ve ilk turda sunulur; ikinci turda agent sonucu vermek zorundadır."""
    return tool_defs if ctx.deps.use_tools and ctx.deps.tools == 0 else []


@hooks.on.before_tool_execute
async def guard_tool(ctx, *, call, tool_def, args):
    """Aynı çağrının tekrarını ve aşırı uzun girdiyi engeller."""
    st: RunState = ctx.deps
    key = (call.tool_name, str(args))
    if len(str(args)) > MAX_TOOL_ARG or key in st.seen:
        db.trace(st.run, "hook", "arac_engellendi", detay=call.tool_name)
        raise ModelRetry("Bu araç çağrısı tekrar ya da çok uzun. Eldeki bilgiyle sonucu ver.")
    st.seen.add(key)
    st.tools += 1
    return args


@hooks.on.after_tool_execute
async def trace_tool(ctx, *, call, tool_def, args, result):
    db.trace(ctx.deps.run, "arac", call.tool_name, detay=f"{args} -> {str(result)[:300]}")
    return result
