# AI log

Claude wrote nearly all of the code, the cleaning script, the tests and the first draft of these documents, in one long session. It was given the brief and the dataset link.

## Prompts

1. The assignment brief, the dataset link, and the instruction to do the assignment.
2. _Khushi to add: your real follow-up prompts_
3. _Khushi to add_

## Where the AI got it wrong

**1. It claimed something about branch margins without checking.**
The dashboard first said that a gap of "a point or two" between branches could come from a single job. Removing each job in turn showed the most one job moves a branch is 1.2 points.
The same check shuffled jobs between branches at random. The spread was as wide as the real one 37% of the time. The headline had said one branch "leads" and another "trails", which made a gap that could be chance sound like performance. The note and headline were both rewritten.

**2. It typed rupee amounts into the report by hand.**
In the first cleaning script, sentences such as "Adds ₹39.9 lakh of revenue" were fixed text. They were correct that day, but would have stayed the same if the data changed. This showed up on reading the script after its first run. They are now calculated.

**3. Its first chart colours failed a contrast check.**
The first pair, teal and pale grey, was run through a colour checker, which failed it. The teal was replaced with a stronger blue. The grey stayed for cost, as background, with figures printed beside every bar.

## Where it helped

- It compared the file with the brief before building, and found that the invoice, payment, status and currency columns did not exist.
- It noticed that the two duplicate rows sit where two missing job numbers should be, so they are probably overwritten jobs and not just extra copies.
- It recounted the totals a second way, without pandas or the cleaning code. Both methods agree to the paisa.
