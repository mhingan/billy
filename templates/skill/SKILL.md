---
name: your-skill-id
description: One sentence on the engineering problem this solves and the concrete outcome. Use when the user asks to do the specific task this skill covers.
license: MIT
metadata:
  title: Your Skill Title
  version: "0.1.0"
  status: experimental
  tags: tag-one, tag-two, tag-three
  tested-with: claude-code
---

# Your Skill Title

## Purpose

The specific failure or cost this Skill prevents, and why an agent gets it wrong without guidance.

## When to use

- Concrete request types that should activate this Skill.

Do not use for: neighbouring problems, each naming the Skill that owns it in backticks.

## Scope and boundaries

In scope: the precise list. Out of scope: the precise list.

## Preconditions

1. What the agent must inspect in the codebase or environment before acting.

## Workflow

1. Ordered, concrete steps. Link references from the step that needs them.

## Decision criteria

| Situation | Prefer | Avoid |
|---|---|---|

## Safety requirements

- Actions that need explicit human approval, and why.

## Verification

1. Evidence that proves the result, with commands, and what to report if it cannot be run.

## Expected output

1. The structure of the deliverable.

## Failure conditions

Stop and ask when: the specific missing information that would change the answer.
