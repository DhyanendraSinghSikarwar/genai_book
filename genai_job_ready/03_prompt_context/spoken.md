# Chapter 3, spoken version: prompt and context engineering

A model only knows what is in the request, plus what it learned in training. So this chapter is about two things. First, writing clear instructions. Second, choosing everything else that goes in with them.

A good prompt says who the reader is, what the one task is, what facts may be used, what the rules are, what shape the answer takes, and what to do when unsure. Make that last one something the model can check, such as, if the document does not state the amount, say unknown.

Start with no examples. Measure. Add examples when the model gets the form wrong, or mixes up two similar cases. In our small test, explaining the confusing labels and adding examples each changed some answers, and each also broke some cases that had worked. That is why you compare case by case. Only the examples picked to resemble each question gave a clear gain.

Put markers around outside text, so instructions and data are easy to tell apart. That helps the model. It does not make you safe.

You may have heard the advice to ask the model to think step by step. It was useful for models that answered straight away. Newer reasoning models think on their own. With them, state the goal and the limits, and choose how much effort they should spend. Then test two or three effort levels.

When one call does too much, split it. Let the model read and extract, and let ordinary code do the arithmetic. Each step becomes easy to test.

Now context. Everything costs tokens, and long input can bury the important part. Set a budget. Keep room for the answer. Cut tool results down to what is needed. Never cut the rules silently.

For long chats you can keep only the last few messages, which forgets early facts. You can summarise, which can quietly change or drop things. Or you can keep key facts in fields, which is exact but only holds what you planned for. Most good systems mix these.

Caching saves money when the start of your request stays the same. So put fixed material first and changing material last. A clock time at the top can ruin it. A different idea, returning an old answer to a similar question, is risky. In our test, how do I not cancel my order was treated as the same question as how do I cancel my order.

Memory is just your program choosing what to send again. Decide what gets written, how old facts are replaced, how one user's facts stay private, and how a user can delete them.

Treat prompts like code. Give each version a number, never edit a released one, test before release, record which version answered, and make going back easy. Tools can also search for better prompts for you, but only after you can measure, and you should check the result on cases they never saw.

Finally, injection. Text from a customer, a web page or an email may contain orders. No wording fully stops this. Limit what the model is allowed to do, check permissions in code, and ask a person before anything risky.

A question to think about: your new prompt fixes ten cases and breaks two. What would you need to know before releasing it?
