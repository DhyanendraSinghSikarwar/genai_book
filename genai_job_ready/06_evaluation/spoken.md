# Chapter 6, spoken version: Evaluation

Evaluation means measuring, in a repeatable way, whether your AI system does its job. Without it, every change is a guess.

Start by writing what success means, in words you can measure. Then build a golden set. That is a reviewed list of test cases, each with a question, the expected result, and who is asking. Take real questions when you can, and add every failure you find. Keep some cases hidden from yourself for a final check.

Use three kinds of graders. Code checks come first, for values, formats and permissions. A model acting as a judge comes second, for meaning and tone. Humans come third, to check the judge and the cases.

A judge must be tested. Label some answers yourself, then measure how many good ones it passes and how many bad ones it catches. In building this chapter, a long and careful judge prompt did much worse than a simple one. So never assume.

For retrieval systems, measure search and answering separately. For agents, check the final result and also the steps, and run each task several times. If one pass in five counts as success, an agent can look perfect, yet fail too often for users to rely on it. Also check the end result. In our test the agent chose the right tool for a broken laptop, then raised the same ticket a second time.

When you compare two versions, ask if the difference is real. With fifty cases, a jump of eight points can easily be luck. Compare the same cases one by one.

In the pipeline, block a change if a critical case fails, such as a permission leak. After release, sample live traffic, run A B tests with a plan fixed in advance, and check that the traffic really split as planned.

The most useful habit is simple. Read the failures yourself, group them, and fix the biggest group.

A question to think about: your judge agrees with you ninety percent of the time. Why might it still be useless?
