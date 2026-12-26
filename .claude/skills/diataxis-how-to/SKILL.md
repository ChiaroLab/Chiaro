---
name: "diataxis-how-to"
description: "Write a Diátaxis how-to guide: a goal-oriented recipe that helps a competent user complete one specific real-world task. Use for task guides, 'how do I...' docs, troubleshooting or configuration recipes, or any request for a how-to guide."
---
 
# Writing a Diátaxis how-to guide
 
A how-to guide is a **recipe**: directions that take an already-competent user from a situation to a specific goal. The reader is *working* (application) and the content is *practical* (action). It answers "How do I...?" and assumes the reader is asking the right question. It is not a lesson, and it doesn't teach.
 
This is one of four Diátaxis types (tutorial, how-to guide, reference, explanation). Check the fit first.
 
## Step 0: Confirm a how-to guide is what's needed
 
| Content is about | Reader needs it for | Type |
|---|---|---|
| Action | Study (learning) | Tutorial |
| Action | Work (getting a task done) | **How-to guide** |
| Cognition | Work (looking things up) | Reference |
| Cognition | Study (understanding) | Explanation |
 
The line is *working vs studying*, not expert vs beginner: how-to guides can cover basic tasks, tutorials can cover advanced ones. If the reader needs to be taught from scratch, use `diataxis-tutorial`. If they want facts, `diataxis-reference`. If they want to understand why, `diataxis-explanation`.
 
## Step 1: Define the goal
 
One guide = one specific, concrete human goal ("Add a new energy carrier to a scenario", "Deploy the API to Cloud Run", "Rotate the database credentials"). Not an open-ended skill area ("Build a web app") and not a tour of a tool's features.
 
Derive goals from what users actually want to *accomplish*, not from the operations the software offers. A list of buttons or functions is reference in disguise. To find candidate goals, look at the README, issues, scripts, CI/deploy files, and recurring support questions, or ask the user which tasks people ask them about most. Write one guide at a time.
 
## Step 2: Gather the real procedure
 
Read the code/config and, where possible, run the procedure yourself so each step is correct. Note:
- prerequisites (the situation the guide starts from)
- the minimal steps in a logical order
- real-world variations that change what the reader must do
- likely failure points
## Step 3: Write it
 
Principles, and why:
 
- **Stay on the goal.** The reader is competent and in the middle of something. Cut teaching, background and digression; link to explanation instead.
- **Handle real-world variation.** A guide that works for only one narrow case is of little use. Use conditionals and let the reader adapt: "If you use X, do Y."
- **Usefulness over completeness.** Start and stop at sensible points. Don't catalogue every option; link to reference.
- **A conditional promise.** "In this situation, follow these steps." Include mental actions and judgment calls, not only keystrokes.
- **Order by real dependencies and by the reader's flow.** Avoid context switching, unresolved loose ends, and backtracking. Anticipate what they'll need next.
- **Skip trivia.** Don't spell out steps any competent practitioner knows. Spend words on purpose-linked details: which setting, what value, for what outcome.
- **Name precisely.** The title says exactly what the guide does: "How to X" (not "X", "About X", or "Should you X?"). Precise titles help readers and search.
### Language
 
- Open by stating purpose: "This guide shows you how to..."
- Conditional imperatives: "If you want X, do Y."
- Link to reference for full option lists and to explanation for reasons.
### Structure
 
```
# How to <specific goal>
 
One or two sentences: what this achieves and when you'd want it.
 
## Prerequisites
What must already be true (brief).
 
## Steps
1. ...
2. ...
   - If <condition>, do <variant>.
 
## Verify (optional)
How to confirm it worked.
 
## Related
Links to reference, explanation, and neighbouring how-to guides.
```
 
## Pitfalls
 
- Teaching or explaining inside the guide.
- Padding with reference-level completeness.
- Writing steps around tool operations rather than the user's goal.
- Vague or mismatched titles.
- A single rigid procedure that breaks when reality differs.
## Before finishing, check
 
- [ ] Title is "How to ..." and names exactly one goal
- [ ] Assumes competence; no lesson content
- [ ] Steps are in a logical order and were tested against the real software
- [ ] Variations are handled with conditionals, not separate essays
- [ ] Options and background are linked, not inlined
Work in small increments: write the one guide that's needed now rather than scaffolding empty sections for the other types.
