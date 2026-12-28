---
name: "diataxis-tutorial"
description: "Write a Diátaxis tutorial: a hands-on, learning-oriented lesson guiding a newcomer along one path to a working result. Use for getting-started guides, first-steps walkthroughs, onboarding lessons, or any request for a tutorial of the user's software."
---
 
# Writing a Diátaxis tutorial
 
A tutorial is a **lesson**. The reader is *studying* (acquisition) and the content is *practical* (action). You are the teacher: you carry responsibility for what the reader does and whether they succeed. The reader only has to follow along. Success means the reader ends with a working result, some confidence, and skills picked up as a side effect of doing.
 
This is one of four Diátaxis documentation types (tutorial, how-to guide, reference, explanation). Mixing them is the most common reason docs fail, so check the fit first.
 
## Step 0: Confirm a tutorial is what's needed
 
| Content is about | Reader needs it for | Type |
|---|---|---|
| Action | Study (learning) | **Tutorial** |
| Action | Work (getting a task done) | How-to guide |
| Cognition | Work (looking things up) | Reference |
| Cognition | Study (understanding) | Explanation |
 
The dividing line is *studying vs working*, not beginner vs expert. If the reader is already competent and has a real task, write a how-to guide instead (use the `diataxis-how-to` skill). If they want to look up facts, use `diataxis-reference`. If they want to understand why, use `diataxis-explanation`. If a request mixes needs, write the tutorial and link out to the others.
 
## Step 1: Gather material
 
- Read the project (README, entry points, examples, tests, CLI/API surface) to find a **small, meaningful, achievable** end result that shows what the software is for. Aim for something finishable in 10-30 minutes.
- Ask the user once, only if unclear: who is the learner, what do they already have installed, what should they have built by the end?
- Choose **one** path. Leave out options and alternatives; they lengthen the lesson and give a beginner choices they can't yet evaluate.
## Step 2: Design the path
 
List the concrete actions in order. For each, note the visible result the learner will see. Every step should produce something they can connect to what they just did; if a step produces nothing visible, merge it with the next one or reorder.
 
Separate what the learner needs to *learn* from what they need to *do*, then design actions that cover the learning as a side effect. Do not announce learning objectives.
 
## Step 3: Write it
 
Principles, and why they matter:
 
- **Don't try to teach; give things to do.** Only the learner can learn. You can only shape the conditions.
- **Show the destination early.** Open with what they will build. Say what they'll *do/build*, not what they'll "learn".
- **Visible results early and often.** Early wins build confidence and prove cause and effect.
- **Narrate expectations.** After each action, say what they should see and show sample output. Warn about likely surprises or mistakes. This lets them self-check.
- **Point out what to notice.** Beginners miss signals in their environment unless told.
- **Minimise explanation.** It interrupts doing. Give one sentence at most, then link to an explanation page for later.
- **Be concrete.** Specific commands, files and values, not placeholders and general rules. Generalisation emerges from concrete experience.
- **Ignore alternatives and edge cases.** Link out if essential.
- **Be reliable.** Learners lose confidence the moment results differ from the text. The tutorial must work every time, for everyone.
- **Make steps repeatable** where possible, since learners often redo a step to confirm it worked.
### Language
 
- Use "we" ("we'll create...") to signal you're doing this together.
- Direct, unambiguous instructions in plain words: "Run:", "Open...", "Add this line...".
- State expected output: "You should see...".
- Acknowledge progress: "You've now got a working X."
### Structure
 
```
# <Outcome-oriented title, e.g. "Build your first pipeline with X">
 
Short intro: what we will build (and a screenshot/output if it helps).
 
## Before you begin
Minimal prerequisites and setup, nothing optional.
 
## Step 1: <action>
Instruction -> expected result -> (what to notice)
 
## Step 2: ...
 
## What you've built
Brief recap of the result, then links: next tutorial, relevant how-to guides, reference, explanation.
```
 
## Step 4: Verify (do not skip)
 
Reliability is the whole point. Run every command and step yourself from a clean state (fresh directory/venv/container if possible) and paste the **real** output, not what you assume it will be. If you cannot run something, say so to the user and mark those steps unverified. Recommend a test with a person unfamiliar with the project when possible: authors can't see their own blind spots.
 
## Pitfalls
 
- Explaining design, theory or history mid-lesson (move to an explanation page, link to it).
- Listing every option/flag (that is reference).
- Branching paths ("if you use Windows... otherwise..."): pick one environment, or write one tutorial per environment.
- Steps that assume knowledge never introduced.
- A tutorial that is really a task recipe for experts.
## Before finishing, check
 
- [ ] One path, one clear end result stated up front
- [ ] Every step has an action and a visible, described result
- [ ] Explanations are minimal and linked out
- [ ] Commands were actually run; outputs are real
- [ ] Ends with what was achieved and where to go next
Work in small increments: write the one tutorial that's needed now rather than scaffolding empty sections for the other types.
