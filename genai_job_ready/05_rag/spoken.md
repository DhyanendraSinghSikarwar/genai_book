# Chapter 5, spoken version: RAG

RAG means retrieval augmented generation. In plain words: first find the right text, then ask the model to answer from it.

Why do we need it? A model has never seen your company's documents. Pasting everything into each question is costly and ignores who is allowed to read what. Training the model on the documents is slow to update and gives no source. RAG finds a few relevant passages and answers from them.

There are two pipelines. The first runs when documents change. It reads the files, cuts them into small pieces called chunks, turns each chunk into a list of numbers called an embedding, and stores it with its permissions and date. The second runs on every question. It removes what this user may not see, searches, reorders the best results, and writes an answer with sources.

The sensible default is hybrid search. That means two searches together: one by meaning, using embeddings, and one by exact words, called B M twenty five. Their lists are merged by position, which is called reciprocal rank fusion. Then a reranker reads the question next to each candidate and reorders them.

Now the variations. Each one fixes a specific failure, so add it only when your tests show that failure.

For messy or follow-up questions, rewrite the query. For different wording, search several phrasings. For very short questions, you can write a pretend answer and search with that; it is called hide, spelled H y D E.

When chunks are too small, search the small piece but return the bigger section around it. When a chunk makes no sense alone, add a line of context before indexing it, or embed the whole document first and cut afterwards, which is late chunking.

For questions about whole documents, search summaries first. For questions that connect many facts, use a graph of who is related to what.

To catch bad results, grade what you retrieved and correct it, or check the answer against the sources. To save money, route easy questions to a cheap path. For multi-step questions, let the model search several times, with a step limit.

For pictures and scans, caption them or search page images. For numbers in databases, let the model write a read-only query.

A very large context window does not remove the need for RAG, because cost, speed and permissions still matter.

In production, three things matter most. Permissions: filter inside the search, before ranking, and protect caches and logs too. Evaluation: measure retrieval and answers separately, and count refusals and leaks. Debugging: ask in order whether the right text was indexed, was retrieved, was ranked high enough, and was used.

Two real lessons from building this chapter. First, search found the right passage every time, but the answers still changed a lot with the prompt, and adding examples made them worse. So measure every prompt change. Second, some answers were right but pointed to the wrong source. Only a citation check caught that.

A question to think about before you continue: an employee asks for a salary band they should not see. At which step do you stop it, and why there?
