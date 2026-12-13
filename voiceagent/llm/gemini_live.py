"""The only module that knows about Gemini. Reconnects with a resumption handle."""
import asyncio, logging
from google import genai
from google.genai import types
from . import base

log = logging.getLogger(__name__)

class GeminiLive:
    def __init__(self, model, system_prompt, tools):
        self.model, self.prompt, self.tools = model, system_prompt, tools
        self.client = genai.Client(http_options={"api_version": "v1beta"})  # reads GEMINI_API_KEY
        self._handle = self._cm = self._session = None

    def _config(self):
        declarations = [types.FunctionDeclaration(
            name=t.name, description=t.description, parameters_json_schema=t.schema,
            behavior=types.Behavior.NON_BLOCKING) for t in self.tools]
        return types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            system_instruction=self.prompt,
            tools=[types.Tool(function_declarations=declarations)],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            session_resumption=types.SessionResumptionConfig(handle=self._handle),
            context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()))

    async def __aenter__(self):
        self._cm = self.client.aio.live.connect(model=self.model, config=self._config())
        self._session = await self._cm.__aenter__()
        return self

    async def __aexit__(self, *exc):
        if self._cm:
            cm, self._cm, self._session = self._cm, None, None
            await cm.__aexit__(*exc)

    async def _reconnect(self):
        await self.__aexit__(None, None, None)
        for attempt in range(5):
            try:
                return await self.__aenter__()
            except Exception:
                log.warning("reconnect attempt %d failed", attempt + 1, exc_info=True)
                await asyncio.sleep(2 ** attempt)
        raise ConnectionError("could not reconnect to the Live API")

    async def _send(self, method, **kwargs):
        if self._session is None:
            return  # reconnecting: drop rather than queue stale audio
        try:
            await getattr(self._session, method)(**kwargs)
        except Exception:
            log.warning("%s failed", method, exc_info=True)

    async def send_audio(self, pcm):
        await self._send("send_realtime_input", audio=types.Blob(data=pcm, mime_type="audio/pcm;rate=16000"))

    async def send_text(self, text):
        await self._send("send_realtime_input", text=text)

    async def send_tool_result(self, call, result):
        response = {"result": result, "scheduling": "WHEN_IDLE"}
        await self._send("send_tool_response", function_responses=[
            types.FunctionResponse(id=call.id, name=call.name, response=response)])

    async def events(self):
        while True:
            try:
                received = False
                async for msg in self._session.receive():  # ends after each turn
                    received = True
                    update = msg.session_resumption_update
                    if update and update.resumable and update.new_handle:
                        self._handle = update.new_handle
                    for event in self._translate(msg):
                        yield event
                    if msg.go_away:
                        await self._reconnect()
                        break
                if not received:
                    await self._reconnect()
            except Exception:
                log.warning("session dropped", exc_info=True)
                await self._reconnect()

    def _translate(self, msg):
        if msg.tool_call:
            for f in msg.tool_call.function_calls:
                yield base.ToolCall(f.id, f.name, dict(f.args or {}))
        if msg.tool_call_cancellation:
            yield base.ToolCancelled(tuple(msg.tool_call_cancellation.ids or ()))
        if msg.usage_metadata:
            yield base.Usage(msg.usage_metadata.model_dump(exclude_none=True, mode="json"))
        content = msg.server_content
        if not content:
            return
        if content.interrupted:
            yield base.Interrupted()
        for role, part in (("user", content.input_transcription), ("agent", content.output_transcription)):
            if part and part.text:
                yield base.Transcript(role, part.text)
        for part in (content.model_turn.parts or []) if content.model_turn else []:
            if part.inline_data and part.inline_data.data:
                yield base.Audio(part.inline_data.data)
        if content.turn_complete:
            yield base.TurnComplete()
