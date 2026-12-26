---
name: "diataxis-explanation"
description: "Write Diátaxis explanation: discursive, understanding-oriented docs covering the why behind software: design decisions, architecture, context, trade-offs. Use for 'About X' pages, concept guides, architecture overviews, or design rationale."
---
 
# Writing Diátaxis explanation
 
Explanation is a **discussion** that deepens and widens understanding. The reader is *studying* (acquisition) and the content is *cognition* (concepts, reasons, context). It answers "Can you tell me about...?" and "Why...?". It's read away from the keyboard, to make sense of the subject, not while doing a task. It isn't urgent for daily work but it is what holds a practitioner's knowledge together.
 
This is one of four Diátaxis types (tutorial, how-to guide, reference, explanation). Check the fit first.
 
## Step 0: Confirm explanation is what's needed
 
| Content is about | Reader needs it for | Type |
|---|---|---|
| Action | Study (learning) | Tutorial |
| Action | Work (getting a task done) | How-to guide |
| Cognition | Work (looking things up) | Reference |
| Cognition | Study (understanding) | **Explanation** |
 
Tests: if a friend said "tell me more about this", your answer would be explanation. Someone reading it mid-task wants reference (`diataxis-reference`) or a recipe (`diataxis-how-to`); someone wanting a guided first experience wants `diataxis-tutorial`.
 
## Step 1: Bound the topic
 
Explanation has open boundaries, so it sprawls unless you fix the scope first. Frame the page around a real or imagined **why/how question** ("Why does the optimiser model uncertainty with scenarios?", "How does the data flow through the system?"). Write the question down; every section should serve it. Titles work with an implied "About": "About the scenario model", "Why we chose X".
 
## Step 2: Gather material, and don't invent reasons
 
Good sources: the code structure and comments, README, commit history and PR discussions, issues, existing design notes, papers or standards the project builds on. **The reasons behind decisions often aren't in the code.** Where rationale, history or trade-offs aren't evident from sources, ask the user (they are the author) rather than fabricating a plausible-sounding story. Clearly separate what is documented fact from the author's stated opinion.
 
## Step 3: Write it
 
Principles, and why:
 
- **Provide context.** Why things are the way they are: design decisions, history, constraints, implications.
- **Make connections.** Relate the topic to neighbouring ideas, including ones outside the project, to build a web of understanding.
- **Discuss, don't dictate.** Cover the bigger picture, choices made and alternatives not taken, and the reasons. Weigh them: some approaches suit some users and situations.
- **Acknowledge perspective.** Software embodies opinions. Say so, present alternatives and counter-examples, and give judgments where appropriate ("A is better than B here because...").
- **Use analogies, and note where they break down.**
- **Show internal mechanics** when that helps explain why something behaves as it does.
- **Stay bounded.** Don't absorb instructions (link to how-to/tutorial) or detailed technical description (link to reference). Mixing them weakens the explanation and hides those parts from readers who expect them elsewhere.
### Structure (flexible, this is prose, not a form)
 
```
# About <topic>   (or: Why ... / How ... works)
 
The question or motivation this page addresses.
 
## Background / context
## How it works at the conceptual level (with a diagram if helpful)
## Design decisions and alternatives considered
## Trade-offs and limitations
## How this connects to other parts / related ideas
 
Links: reference for details, how-to guides for tasks, tutorial to try it.
```
 
Diagrams (architecture, data flow, sequence) are welcome when they carry the explanation; keep them conceptual.
 
## Pitfalls
 
- Instructions or parameter tables creeping in.
- Presenting contested design choices as settled fact.
- Unbounded scope that turns into a wiki dump.
- Invented rationale or history.
- Scattering explanation as fragments in other pages instead of giving it a home (extract it, and link).
## Before finishing, check
 
- [ ] A clear guiding question and bounded scope
- [ ] Reasons, context and alternatives, not just description
- [ ] Nothing fabricated; author opinion marked as such
- [ ] No step-by-step instructions or reference listings (links instead)
- [ ] Connected to related topics and to the other doc types
Work in small increments: write the one explanation that's needed now rather than scaffolding empty sections for the other types.