# Development Log

This document records the architectural decisions, implementation progress, experiments, technical challenges, and lessons learned during the development of the Autonomous Software Team project.

The initial entries were documented retrospectively following implementation.

All the following were completed on 2026-12-27 to 2026-12-28
Time spent, ~8 hours

---

## Entry 001 — LLM API Communication

**Development stage:** Step 1.1 — API Setup and Authentication

### Objective

Establish programmatic communication with a large language model as the foundation for an autonomous software engineering system.

### Implementation

- Configured a Python virtual environment and project dependencies.
- Integrated the OpenAI Python SDK and Responses API.
- Implemented environment-based API authentication.
- Implemented dynamic user input and response extraction.
- Retrieved model metadata and token usage.

### Engineering Decisions

- Selected GPT-6 Luna as the initial development model to minimize API expenditure.
- Used environment variables to separate configuration and credentials from source code.
- Avoided high-level agent frameworks to develop a foundational understanding of LLM infrastructure.

### Challenges

Initially encountered an authentication error because the API key was placed in `.env.example` instead of `.env`. Resolved the issue by distinguishing private credentials from the public configuration template.

### Lessons Learned

LLM inference can be requested programmatically, and API responses contain metadata beyond the generated text. Independent inference requests do not automatically share conversation state.

---

## Entry 002 — Product Manager Specialization

**Development stage:** Step 1.2 — System Instructions and Inference

### Objective

Specialize the generic LLM communication layer into a product manager responsible for software requirements generation.

### Implementation

- Defined product manager responsibilities, restrictions, and deliverables.
- Introduced functional requirements, non-functional requirements, constraints, assumptions, and acceptance criteria.
- Refactored requirements generation into a reusable function.
- Separated product manager logic from terminal interaction.

### Engineering Decisions

Adopted explicit role boundaries to reduce overlapping responsibilities between future agents. The product manager determines what should be built, while architectural and implementation decisions will primarily belong to other agents.

Separated reusable generation logic from the user interface to support future orchestration.

### Lessons Learned

Role-specific instructions influence model behavior without modifying model parameters. However, natural language instructions alone cannot guarantee role adherence or output structure.

### Limitations

Requirements were initially returned as unstructured text, making reliable programmatic processing difficult.

---

## Entry 003 — Resource Accounting and Cost Tracking

**Development stage:** Step 1.3 — Tokens and Context Windows

### Objective

Develop reusable infrastructure for monitoring computational consumption and estimated API expenditure.

### Implementation

- Created `core.usage_tracker.py`.
- Implemented model-specific token cost calculations.
- Introduced cumulative session-level usage tracking.
- Implemented per-agent token and cost accounting.
- Configured maximum output token limits.
- Introduced automated unit testing.

### Engineering Decisions

Separated resource accounting from requirements generation to allow future agents to share a common accounting mechanism.

Used dependency injection to provide a shared UsageTracker object to LLM-powered components.

Maintained model-specific pricing to support heterogeneous model configurations and future cost-performance comparisons.

### Testing

Implemented seven deterministic unit tests covering:

- Model-specific cost calculations.
- Invalid model handling.
- Negative token handling.
- Zero-token requests.
- Small-request costs.
- Cumulative usage tracking.
- Per-agent usage tracking.

**Result:** 7/7 tests passed.

### Challenges

Encountered syntax errors, inconsistent indentation, duplicated test definitions, and mismatched test expectations. Resolved these issues and successfully reran the test suite.

Transitioned to VS Code for improved code editing and debugging.

### Limitations

Cost calculations are estimates rather than exact billing reconciliation. Pricing requires manual maintenance, and usage statistics are currently stored in memory.

---

## Entry 004 — Structured Outputs and Data Contracts

**Development stage:** Step 1.4 — Structured Outputs and Pydantic

### Objective

Replace unstructured requirements with validated, machine-readable data contracts suitable for communication between software engineering agents.

### Implementation

- Created `schemas.py`.
- Defined ProductRequirements and FunctionalRequirement models.
- Integrated OpenAI Structured Outputs.
- Implemented nested requirements with identifiers, priorities, descriptions, and acceptance criteria.
- Introduced custom field and model validation.
- Enforced unique requirement identifiers.
- Implemented JSON serialization and deserialization.
- Introduced handling for unsuccessful and invalid generations.

### Engineering Decisions

Used Pydantic models rather than manually parsing natural language responses.

Introduced nested requirement objects to support future task assignment and requirement traceability.

Separated structural validation from semantic evaluation because a structurally valid response can still contain incomplete or incorrect requirements.

### Testing

Implemented eleven new unit tests covering schema validation, nested objects, invalid priorities, duplicate identifiers, and serialization round-trips.

**Cumulative result:** 18/18 tests passed.

### Limitations

Schema compliance does not guarantee semantic correctness. Requirements are not yet automatically distributed to other agents.

---

## Entry 005 — State Management and Requirements Revision

**Development stage:** Step 1.5 — Conversation State and Memory Management

### Objective

Enable the product manager to maintain and refine application specifications across multiple interactions.

### Implementation

- Created `conversation_state.py`.
- Introduced RequirementRevision and ConversationSnapshot schemas.
- Implemented structured application state.
- Integrated existing requirements into subsequent LLM requests.
- Implemented sequential revision history.
- Introduced deep copying to protect historical snapshots.
- Implemented non-destructive rollback.
- Implemented persistent JSON storage.
- Implemented functional requirement change detection.
- Preserved previous valid requirements when generation fails.

### Engineering Decisions

Adopted structured application state instead of relying exclusively on cumulative conversation history.

This approach provides explicit, task-relevant context and allows the application to control which artifacts are supplied during inference. Reduced context growth is an intended benefit that requires empirical evaluation.

Separated project state from resource accounting so that project resets do not necessarily reset usage statistics.

Implemented non-destructive rollback to preserve the audit trail.

Used deterministic Python logic for requirement change detection rather than additional LLM inference.

Retained JSON-based persistence to avoid premature database integration.

### Testing

Implemented fourteen additional unit tests covering:

- Initial state and revision creation.
- Historical snapshot isolation.
- Revision retrieval and reset.
- Non-destructive rollback.
- Persistent state saving and loading.
- Invalid state restoration.
- Context construction.
- Functional requirement change detection.

**Cumulative result:** 32/32 tests passed.

### Challenges

Initial state-management testing produced four AttributeErrors involving rollback, save, and load methods. These errors identified missing or incorrectly positioned class methods. Corrected the implementation and reran the test suite.

### Current Limitations

- Requirement identifier preservation relies partly on model instructions.
- Structured state may omit earlier conversational rationale.
- Persistent state does not support concurrent writes.
- Change detection currently covers functional requirements only.
- Resource accounting is not persisted between executions.

---

## Current Development Status

Completed Steps 1.1–1.5 of foundational LLM infrastructure.

The current system consists of a stateful product manager component capable of generating, validating, revising, storing, restoring, and comparing structured application requirements while tracking estimated resource consumption.

### Next Steps

- Implement controlled LLM tool calling.
- Introduce external function execution and validation.
- Develop a simulated ticket-management system.
- Establish foundational infrastructure for multi-agent orchestration.

---
