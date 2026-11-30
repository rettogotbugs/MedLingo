# AGENTS.md — MedLingo Engineering & Safety Mandate

> **Persistent operational instructions, clinical safety boundaries, and engineering protocols for all AI agents and developers working on MedLingo.**

---

## 1. Mission & Prototype Philosophy

- **Real, Production-Minded Hackathon Prototype**: Build MedLingo as a solid, end-to-end working software system rather than a superficial proof-of-concept. Every layer—from data ingestion to API responses to frontend views—must be robust, maintainable, and designed with production principles.
- **Functionality Over Mockups**: Prioritize working, testable end-to-end functionality over static UI mocks or non-functional placeholders. Features presented in the UI must connect to live backend APIs, execute real logic, and handle realistic workflows.
- **Zero-Key Out-of-the-Box Startup**: All essential core features must launch and function without requiring external API keys. Always provide offline/local fallbacks, rule-based processors, or deterministic synthetic engines so the application is immediately testable and evaluable upon cloning.

---

## 2. Clinical Safety, Data Privacy & AI Guardrails

- **Synthetic Patient Data ONLY**: Under no circumstances should real Protected Health Information (PHI) or Personally Identifiable Information (PII) be committed, ingested, or processed. All seed fixtures, test fixtures, and user demos must use strictly synthetic, de-identified clinical data (e.g., Synthea-style records or curated synthetic notes).
- **Absolute Diagnostic & Treatment Prohibition**:
  - MedLingo is a communication, translation, and simplification tool designed to bridge the gap between clinical jargon and patient health literacy.
  - **NEVER** generate medical diagnoses.
  - **NEVER** suggest, recommend, or prescribe treatment plans, medication dosages, or clinical interventions.
  - Clearly delineate explanatory content from clinical judgment and include appropriate patient-facing disclaimers.
- **Preserve Missing Information as Unknown**:
  - Never invent, assume, or hallucinate missing clinical facts, lab results, patient history, or context.
  - If a medical record, discharge summary, or lab report lacks key details, explicitly surface and preserve the field as `"Unknown"`, `"Not Documented"`, or `"Unspecified"`.

---

## 3. Technology Stack & Architectural Separation

- **Frontend**: Next.js (App Router), React, TypeScript, Tailwind CSS.
- **Backend**: Python FastAPI with Pydantic v2 schemas and Uvicorn.
- **Persistence**: SQLite (lightweight, zero-config local database, reproducible across environments).
- **Strict Separation of Concerns**:
  - Frontend and backend codebases must remain strictly decoupled (e.g., `/frontend` and `/backend`).
  - Frontend communicates with FastAPI exclusively via typed HTTP REST endpoints.
  - Do not tightly couple backend database models directly to frontend views; communicate over typed API contracts.
- **Reusable Components & Typed APIs**:
  - Frontend components must be modular, accessible, and reusable.
  - Maintain synchronized TypeScript interfaces that match backend Pydantic request/response schemas to guarantee type safety across the boundary.

---

## 4. Reliability, UX & Quality Standards

- **Meaningful Error Handling & Loading States**:
  - All asynchronous interactions (API requests, file uploads, text parsing) must have explicit UI loading indicators (spinners, skeletons).
  - Every error must be caught, logged meaningfully, and presented with actionable, human-friendly error messages rather than raw stack traces or silent failures.
  - Backend endpoints must return standardized HTTP status codes and structured error payloads (e.g., `{ "detail": "...", "code": "..." }`).
- **Test-Driven Rigor for Core Logic**:
  - Core business logic (medical term parsing, translation engines, jargon simplification, score computation, API endpoints) must be covered with automated unit and integration tests (e.g., `pytest` for FastAPI, Vitest/Jest for TypeScript).
- **Verification Rule (No Unverified Claims)**:
  - **Never claim a feature works without actually executing it.** Run the relevant build command, test suite, or curl/API verification before declaring a task complete.

---

## 5. Architecture Governance & Change Protocol

- **Trade-Off Analysis Before Architectural Changes**:
  - Before modifying the database schema, introducing a new major dependency, restructuring directory layouts, or altering API contracts, explicitly explain the rationale and trade-offs (complexity, performance, developer velocity, hackathon constraints).
  - Seek confirmation or document the decision clearly before proceeding with breaking changes.

---

## 6. Docker & Infrastructure Standards

- **Functional Docker Compose**:
  - Keep `docker-compose.yml` fully functional and up-to-date at all times.
  - Both frontend and backend services must build and run harmoniously via a single command:
    ```bash
    docker compose up --build
    ```
- **Documented Setup Commands**:
  - Document all local setup, installation, migration, and test commands in documentation (`README.md` and inline scripts).
  - Provide turnkey scripts for local bare-metal execution as well as containerized workflows.

---

## 7. Incremental Delivery & Milestone Reporting

- **Incremental Execution**: Divide work into discrete, verifiable milestones.
- **Milestone Summary Standard**: After completing each milestone, report back with:
  1. **Files Changed**: List of created, modified, or removed files with relative paths.
  2. **Execution & Test Results**: Exact terminal commands run and their actual output proving the milestone passes (e.g., pytest results, TypeScript compilation checks, Docker health).
  3. **Next Steps**: Clear statement of what will be tackled in the subsequent milestone.
