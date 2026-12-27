# Chapter 11, spoken version: serving, cost and latency

Serving means running a model so many people can use it. Two things matter: how long people wait, and what each answer costs.

A request has two phases. First the model reads the whole prompt in one go. That is called prefill. Then it writes the answer one token at a time. That is called decode. The wait before the first word is the time to first token. The gap between words after that is the time per output token.

While writing, the model keeps notes on every earlier token so it does not reread them. That is the key value cache. It uses a lot of memory, and when many people use the model at once, this cache, not the model itself, is usually what fills the card. To size a graphics card, add the model weights, the cache for all requests in flight, and some spare room.

Modern engines do three clever things. They give out cache memory in small blocks as it is needed, which is called paged attention. They let new requests join the moment another finishes, which is called continuous batching. And they reuse the work for text that many requests start with, which is prefix caching. For that to work, put the unchanging text first.

Speculative decoding is another trick. A small fast model guesses a few words, and the big model checks them all at once. Good guesses save time. Bad guesses cost time.

Quantization stores the model in fewer bits, so it fits on smaller hardware. Always test quality again after it.

If a model is too big for one card, you can split the work of each layer across cards, or give each card some of the layers. If you only need to serve more people, run more copies. Very large services also run prompt reading and answer writing on separate machines.

For engines, v L L M and S G Lang are common choices on graphics cards. Llama dot c p p and Ollama are good on laptops. Hugging Face's text generation inference is now in maintenance mode, so do not start new work on it.

To cut cost, work in this order. Send fewer tokens and ask for shorter answers. Cache repeated prompts. Send work that can wait to a batch service at a lower price. Use a small model for easy questions and a large one for hard ones. Then tune your servers, and only then buy more hardware.

Should you host the model yourself? A rented card costs money every hour, busy or not. An interface from a provider costs money only when you use it. Self-hosting wins with high and steady traffic, or when data must stay inside, and only if you have people to run it. Work out the break-even point, and say clearly which numbers are guesses.

Before going live, test with realistic traffic, watch the slowest users and not only the average, and check that answers are still good after every change.

A question to think about before you continue: your users say the assistant got slow this morning. What are the first three numbers you would look at?
