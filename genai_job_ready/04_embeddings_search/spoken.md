# Chapter 4, spoken version: embeddings and search

Search means putting the most useful items at the top of a list. It is the engine under retrieval augmented generation, and also under product search and support search.

There are two basic ways to do it. The first matches words. The classic method is called B M twenty five. It gives more credit to rare words, stops rewarding the same word again and again, and corrects for long documents. The second way matches meaning. A model turns each text into a list of numbers called an embedding, and texts that mean similar things get similar lists.

How does the model learn that? With pairs that belong together, such as a question and the passage that answers it. Training pulls each pair closer and pushes the other passages away. This is called contrastive learning. The most useful wrong answers are the ones that look right, called hard negatives.

To compare two embeddings you usually use cosine similarity, which looks at direction. If every vector has length one, cosine, dot product and straight line distance all give the same order.

Vectors cost memory. You can cut them short, if the model was trained for that, which is named after nested Russian dolls. You can store each number in fewer bits, even a single bit. Then you take the best hundred candidates and score them again with the full numbers.

There are also ways in between words and meaning. One learns which words should represent a text, including words that are not in it. Another, called ColBERT, keeps one small vector for every word piece and matches them one by one. It is detailed, but it needs much more storage.

When you have millions of vectors, comparing with all of them is too slow. So you use an approximate index, which skips most of them. The most common one is a layered graph: you make long jumps at the top and short steps at the bottom. Another groups vectors into clusters and looks only in the nearest ones. Both have a dial that trades accuracy for speed. Always measure that against an exact search.

Filters are a classic trap. If the index finds its nearest results first and filters afterwards, a user who can see only a few documents may get almost nothing back. You need an index that keeps looking, or a separate partition, or an exact search over the allowed documents.

For choosing a database, start with what you already run. If that is Postgres, its vector extension is a good first choice. Move to a dedicated system when size, filtering or load require it.

Feeding the index is half of the job. Read the files, remove repeated headers, cut them into pieces, and embed only what changed. Deleting a document must delete it from search. And never mix two embedding models in one index. To change models, build a second index, write to both, fill in the old data, compare, switch, and keep the old one for a while.

Finally, measure. Check whether the right item is found, how high it appears, how long it takes, and what it costs. Run your comparisons on real questions, and check whether a gain is bigger than chance.

Four lessons from building this chapter. Adding a general purpose reranker made the results worse on scientific claims. Fine tuning the small embedding model on about eight hundred labelled pairs looked like a big win. But almost all of it came from questions whose answer documents had also been answers in training. On the other questions no clear gain was shown. So always check what your test set shares with your training data. Neither the learned word model nor ColBERT clearly beat the small dense model on this data. And with a strict filter, the default settings of the database version we tested returned less than one result on average instead of ten. The newest version changes that default.

A question to think about: your filtered search returns two results when the user asked for ten. Where would you look first?
