# Chapter 12, spoken version: LLMOps and deployment

LLMOps means keeping a language model application healthy after the demo. You ship changes safely, you see what happens, you watch the money, and you recover fast.

Start with versions. In this kind of system the behaviour changes when the code changes, and also when a prompt, a document, a search index or a vendor model changes. So give each one a version, record them together as a release, and never edit a release.

Next, make every request visible. A trace is the story of one request, step by step, with timings. OpenTelemetry gives standard names for these steps, so you can change the tool that stores them. Those names are still changing, so pin versions. And test your tool. In building this chapter, one backend silently rejected everything, and another showed the wrong text for a standard field.

Then numbers. Count requests, errors, delay, tokens, cost, and how often the system refuses or gives no source. Alert on what users feel, and test the alerts.

Be careful with words people type. Mask before you write, keep less, and limit who can read. Masking tools miss names and identity numbers, so never promise perfection.

Releases should be gradual. First run the new version silently beside the old one. Then give it to a few users. Write the rules for going back before you start. Going back should be one small switch.

When something goes wrong, stop the harm first. Roll back, or turn the feature off. Then find out why, and add a test so it cannot return quietly.

Finally, packaging. A container holds your application and its libraries. Kubernetes runs many copies and sends traffic only to the ones that say they are ready. That one check can stop a bad release by itself.

A question to think about: your costs fell by a third overnight and nobody changed anything. Why might that be bad news?
