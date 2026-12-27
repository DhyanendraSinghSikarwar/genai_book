# Chapter 16, spoken version: GenAI system design

This is the voice version. Listen once, then explain each part aloud in your own words.

One warning first. The designs are practice answers. Their workload numbers are examples I chose, not measurements from a real company.

## What the interviewer wants

You get one vague sentence, like "design a system that answers questions from our documents". The interviewer is not waiting for a list of tools. They want to see how you think. Who uses it? What happens when it is wrong? How big is it? How will you know it works?

## The method

Start with requirements. Ask who the users are, whether the system only reads or also takes actions, and what a mistake costs. Say what is out of scope.

Then data. Where is it, how fresh must it be, and who may see which part.

Then success. Name one business measure, one quality measure, and one thing that must never get worse, such as a data leak. Say how you will test before release and how you will watch after release.

Then numbers. Requests a day become requests a second. Multiply by a peak factor. Turn that into tokens a minute and compare with your provider limits. Then cost per request, per month, and per successful task. Compare the month with your provider's spending cap too: you can be inside the rate limits and still over the cap.

Then the diagram. Draw the live path and the offline path. Pick the smallest model that passes your tests. Use a fixed workflow before an agent.

Finish with safety, delay, failures, rollout and monitoring.

## Six sums to remember

Peak rate is daily requests divided by the seconds in a day, times a peak factor. Requests in flight equal arrival rate times latency. Tokens a minute equal rate times tokens. Cost is tokens times price. Vector storage is items times dimensions times four bytes. Availability of parts in a chain multiplies.

## Twelve designs, one lesson each

Document questions with permissions. Filter inside the search, not after it. A filter applied after an approximate search can return almost nothing for a user who may see little. Copied permissions go stale, so check again before you use a passage.

Support agent. The model never decides who the customer is, whether an order is theirs, or whether a refund is allowed. Code does. Every action can be safely retried. If a check is down, refuse.

Code assistant. Completion and agent work are two different products. Completion must be fast. Agent work is where the money goes.

Document extraction. Use cheap tools first and escalate doubtful pages. Human review often costs more than the models.

Questions over a database. The database role is the security boundary. A query can run without error and still be wrong.

Meeting summaries. Transcription costs much more than summarising, so optimise the right part. Ask for consent, and check the vendor's limit on jobs running at once.

Voice agent. You have about one second. Stream every stage and detect the end of speech well.

Model gateway. Quotas are in tokens. A second provider helps only if it fails independently. If the quota store fails, fall back to a small limit, never to no limit.

Moderation. When violations are rare, most flags can be false, even with a good classifier. If a model is down, hold the post; do not publish it.

Search. Keep the large model off the live path. Use it to prepare data and to handle rare queries.

Research agents. Each step resends history, so tokens grow quickly. Set hard budgets. Do web research first, and never let an agent that has read internal text reach the web.

Evaluation platform. With a small test set, a two point change can easily be noise. Teams must not see each other's data.

## A sample answer

Asked to design document questions, you might say this. "First, some questions. Do different people see different documents? How fast must a removal apply? I will assume yes, and within fifteen minutes. My success measures are correct and cited answers, and zero leaks. At twenty thousand employees I assume forty thousand questions a day, about four a second at peak. I will use hybrid search with the permission filter inside it, a reranker, and a small model for easy questions. If the model is down, I show the search results. If the permission check is down, I show nothing."

## When pushed

If asked for ten times the traffic, say what breaks first and show the sum. If you do not know a number, say how you would measure it. If asked what you would cut for a two week launch, keep permissions, logging and tests, and cut actions and extras.

## To practise

Pick one design. Set a timer for forty five minutes. Talk it through aloud and record yourself. Then write your own design in the project and defend it.
