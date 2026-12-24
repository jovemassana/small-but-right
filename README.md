# small-but-right

[![tests](https://github.com/jovemassana/small-but-right/actions/workflows/tests.yml/badge.svg)](https://github.com/jovemassana/small-but-right/actions/workflows/tests.yml)

**Your system should not break when you switch to a cheaper AI.**

Ask an AI to read an expense claim, apply the company rules and give the amount. It is right most of the time. When it is wrong, it sounds just as sure.

Here the AI does less. It fills in a form and copies the words it took each answer from. A small program checks that those words are really in the message, and does the sums. On 100 new claims, two small AIs and a bigger one then all got every amount right:

![100 new claims, wrong amounts: just asked 8, 3 and 1; with the form 0, 0 and 0](result.svg)

| 100 new claims | Just asked: right | wrong, but sure | With the form: right | wrong, but sure |
|---|---|---|---|---|
| Claude Haiku 4.5 (older, small) | 92 | **8** | 100 | **0** |
| Claude Haiku 5.5 (small) | 96 | **3** | 100 | **0** |
| Claude Sonnet 5.6 (bigger) | 98 | **1** | 100 | **0** |

Where right and wrong do not add up to 100, the AI asked a question that was not needed.

## See it in one minute

You need Python 3.12 or newer. Nothing to install, no AI account: the answers are saved here.

```
python exam.py show cases/exam_2.jsonl haiku 1702-27
python exam.py table cases/exam_2.jsonl
python exam.py wrong cases/exam_2.jsonl haiku just_ask
```

The first shows one claim step by step: the message, the form with the copied words, the sum. The last lists the claims that went wrong, with the message, so you can check who is right.

## How it works

1. **The AI reads.** It answers small closed questions: which day, how much, how many people, is there a receipt? For each answer it copies the words that say so. When the message does not say it, the answer is "not said".
2. **The program checks.** Are the copied words in the message? Is the amount in those words? Is every amount in the message used? If not, the AI gets the form back with a note of what is wrong.
3. **The program decides.** Dates, limits, exchange rates and sums are plain code. The same facts always give the same amount.
4. **One more look, then a person.** When a missing answer changes the amount, the AI looks once more for exactly that. Only then a person is asked. The same happens when the form still has a fault after three tries.

So the AI reads, and the program does the rules and the sums.

## Use it for your own job

It fits when messy text has to go through fixed rules: claims, orders, bookings, forms, returns.

- `form.py`: the questions. Say in everyday words what counts as each answer. Most of our mistakes came from one unclear question, not from the small AI (see below).
- `rules.py`: your rules as code. `POLICY.md`: the same rules in words, for the test without the form.
- `models.json`: any AI with a command that takes a text and prints the answer, one line each.
- `cases/`: your messages with the right answers, best written by somebody who has not seen your form. Then `python exam.py run cases/yours.jsonl haiku`.

## When it does not help

- When there are no fixed rules: advice, tone, ideas.
- When the big AI is right often enough for you and you do it ten times a month. Then just ask.
- When you cannot write down the right answer for a test message. Then you cannot know if it works.

## What went wrong first

The first form failed. With Haiku 5.5 and 100 other new claims (`exam_1`), it was right in 76 and asked a person in the other 24, never with a wrong amount. Just asking had 94 right and 4 wrong.

We read the 24 one by one. 21 had the same cause: *"I drove 60 km to the training centre"*. The form asked "was it the way to work?", and the AI honestly said "not said". The question was bad, not the AI. We wrote in the form what counts as another trip, and added the second look. The same 100 claims then gave 99 right and 1 question. But we knew those claims by then, so that proves nothing.

That is why there is a second exam, the table at the top. We set the pass mark before the run: at least 95 right for the weakest AI, not more than 1 wrong. For that order you have only our word.

## Limits

- All messages are invented, and written by AI models from drawn facts: half by Claude Opus 5.6, half by Sonnet 5.6. Sonnet also sat the exam. Real people write worse.
- One policy, one kind of job, English only, three models from one company, each claim once. 0 wrong of 100 can still mean up to 3 wrong of 100 in the long run.
- The form took work: the policy as code and one round of repairs. That work is the price.
- The same AI costs about the same both ways. You save when a small AI can take the place of a big one: with the form, Claude Code reported $1.32 for 1,000 claims with Haiku 5.5 and $15.54 with Sonnet 5.6. For the older Haiku 4.5 it reported $46, and we did not find out why. Measure your own.
- The program catches words that are not in the message. It does not catch the right words with a wrong meaning.

## Similar work

[Instructor](https://github.com/567-labs/instructor) and [Outlines](https://github.com/dottxt-ai/outlines) make an AI answer in a fixed form. [LangExtract](https://github.com/google/langextract) ties each answer to its place in the text. This is not a library. It is a small worked example with a test that shows how much the form changes for a weak and a strong AI.

## Tests

`python -m unittest discover tests` checks the rules, the form, the table and the counts of the first exam.

MIT licence. The company Harbour Pine and its employees are invented.
