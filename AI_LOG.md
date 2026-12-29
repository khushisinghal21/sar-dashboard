# AI log

Claude wrote nearly all of the code, the cleaning script, the tests and the first draft of these documents, in one session. It was given the brief and the dataset link.

## Prompts

1. The assignment brief, the dataset link, and the instruction to do the assignment.
2. "fix the gaps, test the edge cases, record where it goes wrong and fix it"
3. "are you done with all the edge cases check again"

## What I would ask for first next time

I did not use this prompt. Looking back, these four points in the first prompt would have caught problems earlier:

1. Compare the sheet with the brief and say what is missing. Do not make up any data.
2. List every data problem with example rows, and say whether each was fixed, removed or flagged.
3. Show revenue and GP before and after cleaning, and check the totals with a second method.
4. Then build the dashboard, and try to break it before saying it is done.

## Where the AI got it wrong

**1. It claimed something about branch margins without checking.**
The dashboard first said that a gap of "a point or two" between branches could come from a single job. Removing each job in turn showed the most one job moves a branch is 1.2 points.
The same check shuffled jobs between branches at random. The spread was as wide as the real one 37% of the time. The headline had said one branch "leads" and another "trails", which made a gap that could be chance sound like performance. The note and headline were both rewritten.

**2. It typed rupee amounts into the report by hand.**
In the first cleaning script, sentences such as "Adds ₹39.9 lakh of revenue" were fixed text. They were correct that day, but would have stayed the same if the data changed. This showed up on reading the script after its first run. They are now calculated.

**3. Its first chart colours failed a contrast check.**
The first pair, teal and pale grey, was run through a colour checker, which failed it. The teal was replaced with a stronger blue. The grey stayed for cost, as background, with figures printed beside every bar.

**4. Its own tests passed while real faults were there.**
All 23 tests passed on the first version. Asked to test edge cases, it tried to break the app and found 9 of 15 browser checks failing. The worst: typing a new follow-up date saved the wrong one, 5 Nov 2027 instead of 15 Jan 2027. The full list is in [TESTING.md](TESTING.md).

**5. The second cleaner dropped jobs without saying so.**
A job with a blank booking date disappeared from the totals and from the report. A test that every left-out row must be reported caught it. A 1,500-row trial then found that blank payment dates were written as `NaN`, which broke the build even though every cleaner test passed.

## Where it helped

- It compared the file with the brief before building, and found that the invoice, payment, status and currency columns did not exist.
- It noticed that the two duplicate rows sit where two missing job numbers should be, so they are probably overwritten jobs and not just extra copies.
- It recounted the totals a second way, without pandas or the cleaning code. Both methods agree to the paisa.
