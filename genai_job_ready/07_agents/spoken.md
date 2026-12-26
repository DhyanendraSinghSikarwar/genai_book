# Chapter 7, spoken version: Agents

An agent is a program where a model decides the next step, in a loop, using tools. The model does not run anything. It asks, and your code checks the request and decides whether to do it.

Start with the simplest thing. If you can draw the flowchart, write a fixed workflow. Use an agent only when the steps depend on what you find along the way.

The loop is small. Send the conversation and the tool descriptions. If the model asks for a tool, check the arguments, check the rules, run it, and add the result. If it answers, stop. The real work is around the loop. Limit the steps, the tokens and the time. Stop when the same call repeats. Turn errors into messages the model can act on.

Money and other risky actions need a person. Save the state, stop, and wait. Tie the approval to the exact action, so approving one amount cannot pay another. Only a clear yes counts. If a check fails or an answer is unclear, do nothing. Check the rules again before you act, because things may have changed. Give every write a unique key, so a retry after a crash does nothing twice.

There are several patterns. ReAct decides one step at a time. Plan and execute writes the whole plan first. Reflection checks a draft and tries again, and it helps most when the check is real, like a test or a database fact. With many agents, a supervisor keeps control and hands out work, while a handoff passes the customer to a specialist. Use more than one agent only when the work really splits, because the cost rises quickly.

Memory is just your code choosing what to send next time. Keep the current conversation short. For long term memory, decide who may write, what is never stored, and how it expires.

If the agent runs code, a limited subprocess is not a sandbox. In our test, such code still read its parent's secrets. Use an isolated container or virtual machine.

Assume the model can be tricked by text it reads. So give it only the access it needs, take identity from the login, and put the rules inside the tools.

In our small test, the local model often failed the task, asked odd questions and once told a customer something false. The limits and rules in the code still held. That is the point of them.

A question to think about: your agent gives the right final answer, but took a forbidden step on the way. Is that a pass?
