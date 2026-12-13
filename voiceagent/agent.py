"""Orchestrator: tools run as background tasks so audio keeps flowing."""
import asyncio, time
from .llm import base

class Agent:
    def __init__(self, llm, tools, events, speaker, timeout_s):
        self.llm, self.tools, self.events, self.speaker, self.timeout_s = llm, tools, events, speaker, timeout_s
        self.turn, self.tasks, self.text = 0, {}, {"user": "", "agent": ""}

    async def run(self):
        try:
            async for event in self.llm.events():
                await self.handle(event)
        finally:
            for task in self.tasks.values():
                task.cancel()

    def _flush_text(self):
        for role, text in self.text.items():
            if text.strip():
                self.events.emit("transcript", self.turn, role=role, text=text.strip())
                print(f"{'You' if role == 'user' else 'Agent'}: {text.strip()}", flush=True)
            self.text[role] = ""

    async def handle(self, event):
        match event:
            case base.Audio(data):
                self.speaker.play(data)
            case base.Transcript(role, text):
                self.text[role] += text
            case base.ToolCall():
                self.events.emit("tool_call", self.turn, id=event.id, name=event.name, args=event.args)
                task = self.tasks[event.id] = asyncio.create_task(self._run_tool(event, self.turn))
                task.add_done_callback(lambda _, i=event.id: self.tasks.pop(i, None))
            case base.ToolCancelled(ids):
                for call_id in ids:
                    if call_id in self.tasks:
                        self.tasks[call_id].cancel()
                    self.events.emit("tool_cancelled", self.turn, id=call_id)
            case base.Interrupted():
                self.speaker.flush()  # stop talking the moment the user does
                self.events.emit("interrupted", self.turn)
            case base.TurnComplete():
                self._flush_text()
                self.events.emit("turn_complete", self.turn)
                self.turn += 1
            case base.Usage(counts):
                self.events.emit("usage", self.turn, counts=counts)

    async def _run_tool(self, call, turn):
        start = time.monotonic()
        try:
            result = await asyncio.wait_for(self.tools.call(call.name, call.args), self.timeout_s)
        except asyncio.TimeoutError:
            result = {"error": "the lookup timed out"}
        except Exception as e:
            result = {"error": f"{type(e).__name__}: {e}"}
        self.events.emit("tool_result", turn, id=call.id, name=call.name, result=result,
                         latency_ms=round(1000 * (time.monotonic() - start)))
        await self.llm.send_tool_result(call, result)
