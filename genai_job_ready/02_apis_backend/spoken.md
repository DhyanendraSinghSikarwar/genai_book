# Chapter 2, voice version: APIs, backend and reliability

A call to a language model is a network call. It is slow, it costs money, and it can fail or answer wrongly. The job of the backend engineer is to make it dependable.

Start with waiting. A model call spends most of its time waiting, so we use asynchronous code, which lets one process serve many requests while each one waits. There is one classic mistake. If you put a blocking call inside asynchronous code, everything stops. In a small test, twenty short calls finished in a fifth of a second the right way, and in four seconds the wrong way.

Next, failures. Retry only what can get better: being rate limited, server errors and timeouts. Do not retry your own bad request. Wait longer each time, and add randomness, called jitter, so that many clients do not return at the same moment. Keep one retry layer. If the provider's library retries and you retry too, the calls multiply. And give every request a total deadline.

Then limits. A token bucket is a jar of tokens that refills at a steady pace. Each request takes one. It allows a short burst but keeps the average under control. A concurrency limit is different: it caps how many requests are running right now. When the waiting line is full, say no quickly.

A circuit breaker protects you during a long outage. After several failures in a row it opens, and calls fail at once. After a pause it lets one trial call through. If that works, it closes again. While it is open, a fallback provider can serve. Remember that the second model behaves differently, so test it before you depend on it. And never switch providers in the middle of a streamed answer.

Streaming sends the answer piece by piece. It does not make the model faster, but the user waits less nervously. Two traps: an error can arrive after the stream has already started, and if the user leaves, you should stop the model call so you stop paying.

For structured answers, describe the shape you want and ask the provider to follow it. Then check it yourself anyway. If it fails, send the error back and ask once more. A correctly shaped answer can still be false, so compare it with the source.

Tool calling means the model asks for an action and your program decides whether to run it. Treat the model's request as untrusted. Check permissions, limit the number of turns, and report errors back to the model.

Networks can fail after the work is done, so clients send the same request again. An idempotency key lets the server recognise it and return the old result instead of doing the work twice. Claiming the key must happen in one step, or two requests can both get through.

Finally, money and secrets. Record the tokens used on every attempt, and watch spending per user. Send large jobs that nobody is waiting for through the batch service, which costs half and takes hours. Keep keys out of code, logs and the browser.

In an interview, explain the failure first, then the protection, then what it costs you.
