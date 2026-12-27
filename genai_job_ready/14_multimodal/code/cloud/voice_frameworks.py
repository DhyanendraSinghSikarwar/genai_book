"""The same voice agent in LiveKit Agents and Pipecat. NOT RUN: needs API keys and a transport.

Use requirements-voice.txt. `python -B cloud/voice_frameworks.py` builds the
configuration objects and checks the imports.
"""
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, cli
from livekit.plugins import openai, silero
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (LLMContextAggregatorPair,
                                                                    LLMUserAggregatorParams)

PROMPT = "You are a phone support agent. Reply in one or two short sentences."
server = AgentServer()


@server.rtc_session()
async def livekit_entry(ctx: JobContext):
    """LiveKit: a session owns the stages; rooms carry the audio over WebRTC."""
    session = AgentSession(stt=openai.STT(model="gpt-transcribe"), llm=openai.LLM(model="gpt-6-luna"),
                           tts=openai.TTS(), vad=silero.VAD.load(),
                           turn_handling={"turn_detection": "vad"})
    await session.start(agent=Agent(instructions=PROMPT), room=ctx.room)


def pipecat_pipeline(transport, stt, llm, tts):
    """Pipecat: you list the processors and frames flow through them in order."""
    context = LLMContext(messages=[{"role": "system", "content": PROMPT}])
    user, assistant = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.2))))
    return Pipeline([transport.input(), stt, user, llm, tts, transport.output(), assistant])


if __name__ == "__main__":
    print("imports ok; VAD stop_secs", VADParams(stop_secs=0.2).stop_secs, "; no call made")
