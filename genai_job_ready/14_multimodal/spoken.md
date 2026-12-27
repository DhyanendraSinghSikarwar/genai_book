# Chapter 14, spoken version: Multimodal AI

Multimodal means the system handles more than text: pictures, scanned pages, sound and video. Most of the work is turning those into data you can check.

A vision-language model reads an image by cutting it into small squares. Each square becomes a token. So a bigger image costs more, and a smaller image can lose small print. Always test at the size you really send.

For documents, start with the cheapest reader that works. A digital file often has its text stored inside, so just read it. A scan needs optical character recognition. Tables and columns need a layout tool. Messy and varied pages may need a vision model. A cloud service can do much of this for you, at a price per page.

Never trust a value only because the model sounds sure. Check formats and totals, compare two readers, and send doubtful cases to a person. Save their corrections as new tests.

In our small run, clean pages were easy for every method. On badly degraded pages, small vision models made up values. Classic readers mostly returned less, which is easier to catch.

To search pictures, a model like CLIP puts images and text into one space. For pages full of tables and charts, late interaction keeps many small vectors per page. It sees more detail and needs much more storage. In a multimodal question answering system, find the right page first, then let a model read it. Measure the two steps separately.

Speech to text works well on clean audio and badly in heavy noise. It can also invent words when there is silence, so detect speech first. Give it the names and terms you expect. Before you count errors, write numbers the same way on both sides, or the score means little.

Text to speech needs clean input. Money, dates and order codes should be rewritten as they are spoken, and then tested by ear.

A voice agent has two designs. One chains three parts: listen, think, speak. It is easy to inspect. The other uses a single speech model, which is quicker and hears tone, but is harder to control. In both, the caller judges you by the silence before the reply. So stream everything, keep replies short, and tune how you decide that the caller has finished. Let the caller interrupt.

Image generators start from noise and remove it step by step. A setting called guidance controls how strongly they follow your words. Too little ignores you, too much distorts the picture. A score can miss a broken bicycle, so look at the results.

Each kind of input has its own measure: error rates for text and speech, field accuracy for documents, recall for search, delay and task success for voice. Cost is counted per page, per image and per minute.

Last, treat every picture, file and recording as untrusted. Text hidden in a document must never give your system orders. Get consent before you record or copy a voice, and tell people when they are talking to a machine.
