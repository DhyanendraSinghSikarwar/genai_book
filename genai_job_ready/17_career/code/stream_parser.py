"""Incremental parser for server-sent events. Network chunks can split anywhere."""
import codecs
import re


class SSEParser:
    def __init__(self):
        self.decoder = codecs.getincrementaldecoder("utf-8")()  # holds half characters
        self.buffer = ""
        self.after_cr = False  # last text ended with "\r": skip a following "\n"
        self.event, self.data = "message", []

    def feed(self, chunk: bytes) -> list[tuple[str, str]]:
        text = self.decoder.decode(chunk)
        if text:
            if self.after_cr:
                text = text.removeprefix("\n")
            self.after_cr = text.endswith("\r")
            self.buffer += text
        events = []
        while True:
            end = re.search(r"\r\n|\r|\n", self.buffer)
            if not end:
                return events
            line, self.buffer = self.buffer[:end.start()], self.buffer[end.end():]
            if line == "":  # blank line closes an event
                if self.data:
                    events.append((self.event, "\n".join(self.data)))
                self.event, self.data = "message", []
            elif not line.startswith(":"):  # ":" lines are comments / keep-alives
                field, _, value = line.partition(":")
                value = value.removeprefix(" ")
                if field == "data":
                    self.data.append(value)
                elif field == "event":
                    self.event = value or "message"
