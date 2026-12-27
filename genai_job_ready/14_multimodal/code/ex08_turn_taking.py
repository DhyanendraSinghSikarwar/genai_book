"""Turn taking as a small state machine, including barge-in.

    python -B ex08_turn_taking.py
No models: this is the control logic that sits between them.
"""
from dataclasses import dataclass, field


@dataclass
class Call:
    state: str = "listening"            # listening -> thinking -> speaking
    log: list = field(default_factory=list)
    reply_id: int = 0                   # late results from a cancelled reply are dropped

    def on_end_of_turn(self):
        if self.state == "listening":
            self.state, self.reply_id = "thinking", self.reply_id + 1
            self.log.append(f"start reply {self.reply_id}")
        return self.reply_id

    def on_audio_ready(self, reply_id):
        if reply_id != self.reply_id or self.state != "thinking":
            self.log.append(f"drop stale reply {reply_id}")
            return False
        self.state = "speaking"
        self.log.append(f"play reply {reply_id}")
        return True

    def on_user_speech(self, milliseconds):
        """Barge-in. Very short sounds (a cough, 'mm') do not interrupt."""
        if self.state == "listening" or milliseconds < 300:
            return
        self.log.append(f"cancel reply {self.reply_id} while {self.state}")
        self.state = "listening"

    def on_playback_done(self):
        if self.state == "speaking":
            self.state = "listening"


if __name__ == "__main__":
    call = Call()
    first = call.on_end_of_turn()
    assert call.on_audio_ready(first)
    call.on_user_speech(120)                      # a cough
    assert call.state == "speaking"
    call.on_user_speech(600)                      # a real interruption
    assert call.state == "listening"
    second = call.on_end_of_turn()
    assert not call.on_audio_ready(first)         # the old reply arrives late
    assert call.on_audio_ready(second)
    call.on_playback_done()
    assert call.state == "listening"
    print("\n".join(call.log))
