# Chapter 13, spoken version: Security and safety

A language model reads instructions and data as one stream of text. It cannot reliably tell them apart. So start every design with one assumption. The model can be fooled.

Picture a help desk assistant. Someone uploads a travel note with one hidden instruction, to email private data outside. An honest employee asks about travel. The assistant reads the note. That is indirect prompt injection, and the employee never sees it.

You cannot fully fix injection. What you can do is limit what a fooled model is able to do. Take the user's identity from the login, never from the model. Filter documents by permission before the search returns them. Give few, narrow tools. Ask a person before money moves or something is deleted, and show the exact action.

Watch for three things together. Untrusted text, private data, and a way to send data out or change something. With all three in one session, assume it can be abused.

Treat model output like input from a stranger. A picture link in an answer can carry data away the moment the screen loads it. So remove remote images and unknown links, and escape everything else. Write filters that keep only the shapes you expect. In this chapter's toy, a filter that removed bad looking links passed its tests and still leaked.

Know the OWASP list for language model applications. The 2026 edition starts with prompt injection, sensitive information disclosure and excessive agency. It goes on to supply chain, poisoning, unbounded consumption, misinformation, hidden context, vector weaknesses and output handling.

Detectors help, but measure them. In our small test, an injection classifier caught all six attacks, but also flagged two harmless messages. A safety model caught the harmful requests that the injection classifier ignored. Different tools answer different questions.

For personal data, patterns find fixed formats, and language tools find names. Both miss things. Test on your own examples.

Red team your own system. Judge by effects, such as money moved or data shown. First prove that each attack works without the defence. Otherwise a passing test means nothing.

Your supply chain matters too. In May 2026, a malicious version of a popular guardrail library was published. Some model file formats can run code when loaded. Pin versions and check what you download.

For law, know the basics and check the dates yourself. India's data protection duties mainly start in May 2027. The European AI Act already requires telling people they are dealing with AI, and its high risk duties were moved to December 2027.

A question to think about. Your assistant passed every test you wrote. What did you not think to test?
