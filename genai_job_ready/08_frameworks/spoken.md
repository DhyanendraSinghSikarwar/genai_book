# Chapter 8, spoken version: Agent frameworks

Imagine a customer writes that their order arrived broken and asks for a refund. The agent looks up the order, proposes the refund, and then has to wait for a person to say yes. That wait may take hours. Meanwhile the server may restart. This one situation explains most of why agent frameworks exist.

An agent is a loop. The model asks for a tool, your code runs it, and the result goes back. You can write that loop yourself in a short file, and you should, at least once. After that you know exactly what a framework has to replace.

LangGraph is the name you will hear most. It treats the agent as a graph. There is a shared state, there are steps called nodes, and there are arrows between them. After each step it saves a checkpoint. A node can interrupt, which means it stops and asks a question. Later, even in another process, you send the answer and it continues.

There is one surprise that interviewers like. When you resume, the whole step runs again from its beginning. So anything you did before the question happens twice. And a checkpoint does not promise that an action happens only once. If the program dies right after the refund and before the save, the step runs again. What protects the money is a unique key in your database.

There are many other names. LangChain gives building blocks and a ready agent on top of LangGraph. LlamaIndex and Haystack are strong when the work is mostly about documents. The model companies and cloud companies each have their own kit, such as the ones from Anthropic, OpenAI, Google, Microsoft and Amazon. Some tools are for hosting agents, and some are visual builders where you connect boxes. A few old favourites are now archived, so check the project's status before you choose.

Here is what we saw when we measured. For one small task, the ordinary frameworks all made the same number of model requests. They differed in how much text they sent. The big ready-made harnesses sent much more. So a framework does not make the model smarter. In fact, when we tried a small real model, it skipped the order lookup and invented a refund amount, in the plain version and in the graph version alike.

So how do you choose? Start simple. Add a framework when you can name what it gives you, such as pausing for days, or branching, or your company's standard. Keep your tools as plain functions, so you can change your mind later.

A question to think about: if your framework disappeared tomorrow, which parts of your agent would you have to write again?
