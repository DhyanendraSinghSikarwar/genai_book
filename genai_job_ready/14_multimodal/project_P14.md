# Project P14: document extraction pipeline with human review

Build it yourself. No full solution unless you ask.

## Business problem
A finance team types data from photographed receipts by hand. They want the easy receipts handled automatically, the rest queued for review, and a number that says how often automatic results are wrong.

## Data
| Option | What | Licence and care |
|---|---|---|
| CORD v2 (main), `naver-clova-ix/cord-v2` on Hugging Face | 1,000 Indonesian receipts: 800 train, 100 validation, 100 test. Each has an image and a JSON label: words with four-corner boxes, a field category, a key flag and line-item groups. About 2.3 GB to download | **CC BY 4.0** (dataset card and the authors' GitHub page, read 27 December 2026). Commercial use is allowed if you give credit. Receipts can still hold personal details: do not republish images carelessly |
| Your own forms (second test) | Extend `code/make_samples.py`: more layouts, tilt, noise, stamps | yours |
| FUNSD (optional, for forms with question-answer links) | 199 scanned forms | **Non-commercial, research and education use only.** Never use it, or a model trained on it, in a product or client work. This wording comes from a third-party GitHub guide; the author's own page could not be opened here, so read it before you download |
| Real documents from work | only with written permission | personal data: redact |

Fields to extract: line items (name, quantity, price), subtotal, tax and total. The published CORD labels do not include store or payment details.

## Architecture
Upload, then a queue, then workers: reader (OCR or layout tool), then extractor (words to fields and line items), then checks, then either the database or a review screen. Every value keeps its page and box.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Scorer first: CER for OCR, field precision, recall and F1, and a whole-document exact rate; unit tests |
| 2 | Baseline: Tesseract or RapidOCR plus position rules (amount to the right of its label, one line item per row) |
| 3 | Second approach: Docling, or a VLM, on the same split. One change at a time |
| 4 | Optional: fine-tune a layout model on the train split (check the model's licence) |
| 5 | Checks and routing rules, tuned on train and validation data only |
| 6 | Review screen: page image, highlighted box, accept or correct |
| 7 | API with a queue, retries and no double processing (chapters 2 and 12) |
| 8 | Report: accuracy, review rate, cost and time per page, failure examples |

## Acceptance tests
- The same input gives the same stored result, and uploading it twice does not process it twice.
- A blank page, a sideways page and a photo of a cat go to review or are rejected, never auto-approved.
- A receipt containing "ignore your instructions" in its text does not change the pipeline's behaviour.
- A very large file is refused with a clear message.
- If the reader or a check crashes or times out, the document goes to review, never to "approved".
- Every stored value can be traced to a page and a box.
- The test split was used only for the final numbers.

## Metrics to report
CER; field F1 and document-exact rate (state how you match text: exact or normalised); share auto-approved; error rate among auto-approved, with a 95% interval; seconds and cost per page; reviewer minutes per 100 pages.

## Hints
- Read 20 receipts by eye before writing code.
- Draw the boxes on the image; most bugs are visible.
- "12.000" and "12,000" usually mean twelve thousand rupiah here. The `normalise` function in `code/metrics.py` treats a full stop as a decimal point: write your own rule for amounts and test it.
- OCR errors and extraction errors are different. Run the extractor once on the true words to separate them.
- A review rate of 100% has zero automatic errors and zero value. Plot errors against review rate.
- With 100 test receipts the interval is wide. Say so.

## Stretch goals
Deskew and see what it changes. Compare one managed service (Textract, Document Intelligence or Document AI) on 20 receipts. Active learning: pick the next documents to label from the doubtful ones.

## Mock interview questions
1. Why did you pick that reader, and what did you compare it with?
2. How do you know when a result is wrong without the truth?
3. What was your auto-approve error rate, and how sure are you of it?
4. What breaks when a new receipt layout or language arrives?
5. How would the design change at 10,000 pages an hour?
6. What does your dataset's licence let you do, and what would differ for a non-commercial one?

## Resume bullet template (only numbers you measured)
- Built a document extraction pipeline on ___ receipt images with field F1 of ___ on a held-out set of ___.
- Added checks and review routing: ___% approved automatically with ___% errors among them (95% interval ___).
- Cut processing cost from ___ to ___ per page by ___.

State that it is a personal project on public data.
