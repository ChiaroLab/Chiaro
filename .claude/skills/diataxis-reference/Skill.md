---
name: "diataxis-reference"
description: "Write Diátaxis reference documentation: neutral, accurate, structured descriptions of software machinery (APIs, CLI, config, data models, errors). Use for API/CLI/config reference, schema docs, or any request for reference docs."
---
 
# Writing Diátaxis reference documentation
 
Reference is a **technical description of the machinery**: what exists, what it does, and how to operate it. The reader is *working* (application) and the content is *cognition* (facts they consult, not read through). Unlike the other types, it is driven by the product itself rather than by user activities. Users must be able to trust it completely.
 
This is one of four Diátaxis types (tutorial, how-to guide, reference, explanation). Check the fit first.
 
## Step 0: Confirm reference is what's needed
 
| Content is about | Reader needs it for | Type |
|---|---|---|
| Action | Study (learning) | Tutorial |
| Action | Work (getting a task done) | How-to guide |
| Cognition | Work (looking things up) | **Reference** |
| Cognition | Study (understanding) | Explanation |
 
Test: would someone reach for this *while doing a task* (reference), or after stepping back to think about the subject (explanation)? If the text instructs (`diataxis-how-to`, `diataxis-tutorial`) or discusses why (`diataxis-explanation`), it doesn't belong here.
 
## Step 1: Find the source of truth
 
Reference must match the software exactly, so derive it from the code, not from memory or from other docs. Read the source, type hints, docstrings, schemas, CLI parsers (`--help`), config loaders, and error definitions. Where the project can generate reference from code (docstrings, OpenAPI, argparse/click, JSON Schema, Sphinx autodoc, typedoc), prefer that for the mechanical parts: generated output stays faithful to the code. It is rarely the whole picture, so hand-write what generation can't give: overview of each module's role, constraints, defaults rationale-free, cross-references, examples.
 
If you can't determine a fact from the code, ask the user or mark it clearly as unknown. Never guess in reference.
 
## Step 2: Mirror the structure of the machinery
 
Organise the docs the way the software is organised (packages, modules, commands, resources, config sections) so readers can navigate the code and the docs together. Don't force an artificial structure, and don't organise by user task.
 
## Step 3: Write it
 
Principles, and why:
 
- **Describe, and only describe.** Neutral, objective, factual, austere. Explaining, instructing and opining feel natural but undermine accuracy and scannability. When they're needed, link to the right doc.
- **Use consistent patterns.** Same template for every function/command/option, same order, same terms. Readers learn where to look once.
- **Be complete and authoritative.** List every command, option, parameter, default, type, constraint, return value, limitation and error message. No hedging ("should usually", "I think").
- **Add short examples.** A brief usage example shows context without becoming a tutorial.
- **State normative rules clearly:** what must be used, what must not, when something applies. Include warnings where they matter.
- **Keep it scannable:** tables, lists, headings, code blocks. No stylistic flourishes or varied vocabulary.
### Suggested per-item template (adapt to the item type)
 
```
## `name`
One-line description of what it is/does.
 
**Signature / usage**
`...`
 
**Parameters / options**
| Name | Type | Default | Description |
|---|---|---|---|
 
**Returns / output**
 
**Errors / raises**
 
**Notes / constraints / warnings**
 
**Example**
```
 
For a whole-project reference page set, typical sections are: CLI, public API, configuration, data formats/schemas, environment variables, error codes, version/compatibility.
 
## Pitfalls
 
- Slipping in instructions, recipes, opinions, speculation or history.
- Ambiguity, doubt, or documenting behaviour you haven't verified.
- Letting examples grow into justifications or comparisons (that's explanation).
- Relying only on auto-generated output, or on none at all.
- Inconsistent structure between items.
## Before finishing, check
 
- [ ] Every fact was checked against the code or generated from it
- [ ] Same template and terminology throughout
- [ ] Nothing instructional or explanatory; links to the other doc types where needed
- [ ] Structure mirrors the software
- [ ] Examples are short and actually run
Work in small increments: document the part that's needed now rather than scaffolding empty sections for the other types.
