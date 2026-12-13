"""python -m unittest  (needs DATA_DIR, no API key). A fake model proves the provider boundary."""
import asyncio, json, pathlib, tempfile, unittest
from voiceagent import data
from voiceagent.agent import Agent
from voiceagent.events import EventLog
from voiceagent.llm import base
from voiceagent.tools import mcp_tools

class FakeLLM:
    def __init__(self):
        self.results, self.done = [], asyncio.Event()
    async def events(self):
        yield base.ToolCall("1", "find_campaigns", {"search": "Nike"})
        yield base.Audio(b"still talking")  # must arrive while the tool is running
        await self.done.wait()
    async def send_tool_result(self, call, result):
        self.results.append(result)
        self.done.set()

class Speaker:
    heard = b""
    def play(self, data): self.heard += data
    def flush(self): pass

class AgentTest(unittest.IsolatedAsyncioTestCase):
    async def test_tool_runs_over_mcp_without_blocking_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            log, llm, speaker = EventLog(pathlib.Path(tmp)), FakeLLM(), Speaker()
            async with mcp_tools() as tools:
                self.assertEqual(len(await tools.list()), len(data.TOOLS))
                await asyncio.wait_for(Agent(llm, tools, log, speaker, 10).run(), 30)
            log.close()
            kinds = [json.loads(l)["kind"] for l in next(pathlib.Path(tmp).glob("*.jsonl")).open()]
        self.assertEqual(speaker.heard, b"still talking")
        self.assertTrue(llm.results[0]["campaigns"])
        self.assertEqual(kinds, ["tool_call", "tool_result"])

class DataTest(unittest.TestCase):
    def test_rejects_unknown_grouping(self):
        with self.assertRaises(ValueError):
            data.get_performance("x", group_by="1; DROP TABLE ads")
