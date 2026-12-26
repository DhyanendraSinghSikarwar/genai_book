# Chapter 9, spoken version: MCP and agent protocols

Imagine a support team with three AI apps and four business systems. If every app writes its own connector to every system, you maintain twelve pieces of glue code. With the Model Context Protocol, usually called MCP, each system is wrapped once as a server, and each app learns the protocol once.

There are three roles. The host is the AI application. It holds the model and asks the user for consent. Inside it, a client talks to exactly one server. The server offers three things: tools, which the model decides to use; resources, which the application reads; and prompts, which the user picks.

MCP is not the same as function calling. Function calling is how a model asks for a tool. MCP is how the application finds that tool and runs it somewhere else.

The newest version of the protocol, from July 2026, has no handshake and no session. Every request says which version it speaks. When a server needs to ask the user something, it answers "input required", and the client sends the request again with the answer.

Over the network, the server checks tokens. It does not create them. It checks who issued the token, who it was meant for, when it expires and what it allows. It must never pass the user's token on to another service.

The biggest risk is text. A tool description or a tool result can carry hidden instructions. Filters catch the obvious cases and miss the polite ones. What really protects you is boring: take the identity from the token and never from the model, give each agent the smallest set of tools, ask a person before money moves, and write an audit record.

Two neighbours are worth knowing. A2A lets one agent hand a whole task to another agent. An Agent Skill is a folder of instructions that teaches an agent how to do a job.

A question to think about: if the model in your application were tricked today, what is the worst thing your tools would let it do?
