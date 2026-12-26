# Chapter 1, spoken version: LLM foundations

A large language model does one thing: given some text, it gives a probability to every possible next piece of text. It picks one, adds it, and repeats. Everything else in this chapter explains a part of that loop.

First, the text is cut into tokens. A token may be a word, part of a word, or a single byte. The common method is called byte pair encoding. It starts with characters and keeps joining the pair that appears most often. Tokens matter because you pay for them, the context limit counts them, and some languages need far more of them than English does.

Each token becomes a list of numbers, called an embedding. Then comes attention. Every token asks a question, every earlier token offers a label and some content, and the model mixes the content of the tokens whose labels match the question. Because attention alone ignores order, the model also needs position information. Many open models rotate the question and label vectors according to position.

To choose the next token, we can take the most likely one, or sample. Temperature makes the choice sharper or flatter. Top k, top p and min p remove unlikely tokens before sampling. Check your provider, because several current models no longer let you set these.

The context window is the most text the model can handle at once, including its own answer. A bigger window is not a reason to send everything. Cost rises, and quality can fall.

While generating, the model keeps the keys and values it has already computed. This is the key value cache. It is the reason generation is fast enough to use, and the reason long conversations use so much memory.

Models are trained in stages. Pretraining teaches it to continue text. Instruction tuning teaches it to follow requests. Preference tuning, or reinforcement learning, teaches it which answers people or checkers prefer. Reasoning models are further trained to think before answering, and you pay for that thinking.

To choose a model, do not start from a leaderboard. Write a small test set from your own task, run a few candidates, and compare quality, cost and speed. Pick the cheapest one that clearly meets the bar.

A question to think about: your prompt is three thousand tokens and the answer is fifty. Which costs you more time, and which costs you more money?
