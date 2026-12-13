"""python main.py         voice (headphones)
python main.py --text      type questions, read the transcript; no audio devices needed"""
import argparse, asyncio, logging
from dotenv import load_dotenv
load_dotenv()  # before config reads the environment
from voiceagent import config, llm
from voiceagent.agent import Agent
from voiceagent.events import EventLog
from voiceagent.tools import mcp_tools

class Silent:
    def play(self, data): pass
    def flush(self): pass

async def stream_text(send):
    while (line := await asyncio.to_thread(input)).strip().lower() not in ("quit", "exit"):
        if line.strip():
            await send(line)

async def run(text_mode):
    if text_mode:
        speaker, source = Silent(), stream_text
    else:
        from voiceagent import audio
        speaker, source = audio.Speaker(), audio.stream_mic
    events = EventLog(config.LOG_DIR)
    async with mcp_tools() as tools:
        specs = await tools.list()
        events.emit("session_start", provider=config.PROVIDER, model=config.MODEL,
                    system_prompt=config.SYSTEM_PROMPT, tools=[s.name for s in specs])
        async with llm.create(config.PROVIDER, config.MODEL, config.SYSTEM_PROMPT, specs) as model:
            agent = Agent(model, tools, events, speaker, config.TOOL_TIMEOUT_S)
            print("Ready." + (" Type a question, or quit." if text_mode else " Speak; Ctrl+C to stop."))
            async def send_typed(line):
                events.emit("typed_input", agent.turn, text=line)
                await model.send_text(line)
            send = send_typed if text_mode else model.send_audio
            tasks = [asyncio.create_task(agent.run()), asyncio.create_task(source(send))]
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                events.emit("session_end", agent.turn)
                events.close()

if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    args = argparse.ArgumentParser()
    args.add_argument("--text", action="store_true")
    try:
        asyncio.run(run(args.parse_args().text))
    except KeyboardInterrupt:
        pass
