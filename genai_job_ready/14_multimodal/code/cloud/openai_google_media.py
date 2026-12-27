"""OpenAI and Google media APIs. NOT RUN: no API keys.

`python -B cloud/openai_google_media.py` checks that the libraries import.
Model IDs change often. Check the deprecation page before you use one.
"""
import base64

from google import genai
from openai import AsyncOpenAI, OpenAI


def transcribe(path):
    with open(path, "rb") as audio:
        return OpenAI().audio.transcriptions.create(model="gpt-transcribe", file=audio).text


def make_image(prompt, out="image.png"):
    result = OpenAI().images.generate(model="gpt-image-2.6-flare", prompt=prompt, size="1024x1024")
    with open(out, "wb") as f:
        f.write(base64.b64decode(result.data[0].b64_json))


async def realtime_voice(microphone_chunks, speaker):
    """Speech in, speech out over one WebSocket, with server-side turn detection.

    microphone_chunks: async iterator of 24 kHz 16-bit mono PCM bytes.
    speaker: object with play(bytes), played_ms() and stop().
    """
    import asyncio

    async with AsyncOpenAI().realtime.connect(model="gpt-realtime-2.1-mini") as conn:
        await conn.session.update(session={
            "type": "realtime",
            "instructions": "You are a phone support agent. Be brief.",
            "audio": {"input": {"turn_detection": {"type": "semantic_vad", "eagerness": "auto"}}}})

        async def send():
            async for chunk in microphone_chunks:
                await conn.input_audio_buffer.append(audio=base64.b64encode(chunk).decode())

        sender = asyncio.create_task(send())
        item_id, cut = None, set()
        async for event in conn:
            if event.type == "response.output_audio.delta":
                if event.item_id in cut:             # late audio of an interrupted reply
                    continue
                item_id = event.item_id
                speaker.play(base64.b64decode(event.delta))
            elif event.type == "input_audio_buffer.speech_started" and item_id:
                heard = speaker.played_ms()          # barge-in: stop, then tell the model
                speaker.stop()                       # how much the caller actually heard
                await conn.conversation.item.truncate(item_id=item_id, content_index=0, audio_end_ms=heard)
                cut.add(item_id)
                item_id = None
            elif event.type == "error":
                raise RuntimeError(event.error.message)
        sender.cancel()


def gemini_read_image(path, question, model="gemini-3.8-flash"):
    from google.genai import types

    with open(path, "rb") as f:
        part = types.Part.from_bytes(data=f.read(), mime_type="image/png")
    return genai.Client().models.generate_content(model=model, contents=[part, question]).text


if __name__ == "__main__":
    print("imports ok; no API call made")
