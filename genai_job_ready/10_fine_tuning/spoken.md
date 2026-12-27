# Chapter 10, spoken version: Fine-tuning

Fine-tuning means training an existing model further on your own examples, so its weights change. It is powerful, but it is rarely the first thing to try.

Start with a test set and a good prompt. If the model is missing facts, or the facts change often, give it documents at question time. That is retrieval. Fine-tune when the problem is behaviour: a strict format, a tone, a narrow skill, or the need for a smaller and cheaper model.

Before you train, measure simple baselines. In this chapter, a classic word counting classifier was very hard to beat. That is a normal and useful result.

Data matters most. Remove duplicates. Make sure no test example appears in training. We found some that did, inside a well known public data set. Exact matching is not enough. In our case about one test message in twenty still had a near copy in the training data. The results held without them, but you only know that if you check. Check that the chat format is exactly what the model expects, and that the loss is computed only on the answer.

The most common method is called LoRA. The original weights are frozen. Beside each layer you add two thin matrices and train only those. One of them starts at zero, so at the first step the model behaves exactly like the original. The file you save is small, and you can fold it back into the model afterwards.

Q LoRA does the same, but keeps the frozen weights in four bits. It saves memory, not time.

After teaching a model with ideal answers, you can teach preferences, by showing a better and a worse answer. That is D P O. If you can score an answer automatically, for example by running tests, you can use reinforcement fine-tuning instead. Your scoring code then becomes the most important code, because the model will find its weak spots.

Distillation means a small model learns from a large one. It is a good way to cut cost.

Always check what you broke. When we trained on banking text only, the model got much better at banking language and worse at simple general questions.

Hosted fine-tuning services change quickly. One large provider closed its self serve service in December twenty twenty six. So keep your data and your test set, so you can move.

A question to think about: your fine-tuned model is excellent on the test set. What would you check before you believe it?
