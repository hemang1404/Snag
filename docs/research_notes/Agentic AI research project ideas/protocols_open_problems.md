# Agent Protocols, Infrastructure, Open Problems, and Buildable Project Concepts (2025-2026)

Evidence labels used below: **[STRONG]** = primary spec, official blog or arXiv abstract read directly. **[SECONDARY]** = vendor blog, third-party write-up or search snippet I did not fully verify. **[UNVERIFIED]** = from memory or a single weak source, so confirm before relying on it.

## Q1. What new MCP / A2A / observability / identity / payments features exist in 2025-2026 that few apps use yet?

### Takeaway
MCP changed a lot in 18 months. 2025-06-18 added structured tool output, elicitation and resource links. 2025-11-25 added URL-mode elicitation, sampling-with-tools, icons, CIMD auth and experimental Tasks. The 2026-07-28 release made the core stateless, replaced server-initiated elicitation and sampling with "Multi Round-Trip Requests", moved Tasks into an extension, and **deprecated Sampling, Roots and Logging**. MCP Apps (interactive UI in an iframe) has been a stable official extension since 2026-01-26. A2A reached v1.0 in March 2026 with signed Agent Cards and multi-tenancy. OTel GenAI agent spans (`invoke_agent`, `execute_tool`) are still in "Development" status. Agent identity is converging on HTTP Message Signatures (IETF Web Bot Auth) and payments on x402, AP2, ACP and MPP. A student project should target the 2026-07-28 MCP shape. Building on sampling is now a dead end.

### Cited Findings

**MCP spec timeline**
- **2025-06-18 revision [STRONG]:** removed JSON-RPC batching. Added **structured tool output** (`structuredContent` + `outputSchema`, PR #371), **elicitation** (servers request user input mid-interaction, PR #382), and **resource links** in tool results (PR #603). MCP servers are now classified as OAuth Resource Servers with protected-resource metadata, and clients must implement RFC 8707 Resource Indicators. Also added a `title` field for display names and `_meta` on more types. — [MCP 2025-06-18 changelog](https://modelcontextprotocol.io/specification/2025-06-18/changelog)
  - *Buildable implication:* typed `outputSchema` lets a Next.js UI render tool results as real components, not text blobs. Elicitation gives a protocol-native human-in-the-loop (HITL) form instead of a custom "confirm?" chat turn.
- **2025-11-25 revision [STRONG]:**
  - **URL-mode elicitation** (SEP-1036): the server sends the user to a URL for sensitive steps such as OAuth or payment, so secrets never pass through the client.
  - **Tool calling inside sampling** via `tools`/`toolChoice` (SEP-1577).
  - **Experimental Tasks**, durable requests with polling and deferred results (SEP-1686).
  - Icons on tools, resources and prompts (SEP-973).
  - Incremental scope consent via `WWW-Authenticate` (SEP-835).
  - OAuth **Client ID Metadata Documents** (CIMD) as the recommended client registration (SEP-991).
  - OpenID Connect discovery.
  - Elicitation enums: single and multi-select, titled options, defaults (SEP-1330, SEP-1034).
  - Input-validation errors returned as tool errors so the model can self-correct (SEP-1303).
  - JSON Schema 2020-12 as the default dialect (SEP-1613).
  - Formal governance, Working Groups and SDK tiering (SEP-932, 1302, 1730).

  — [MCP 2025-11-25 changelog](https://modelcontextprotocol.io/specification/2025-11-25/changelog)
  - *Buildable implication:* a "step-up consent" demo. The agent starts with a narrow scope and requests more scope (SEP-835) only when a tool needs it. Each escalation shows up in the UI. Few apps show incremental consent today.
- **2026-07-28 revision, the largest so far, with breaking changes [STRONG]:**
  - **Stateless core:** the `initialize` handshake and `Mcp-Session-Id` are retired (SEP-2575, SEP-2567). Each request carries version, client identity and capabilities in `_meta`. `server/discover` is optional.
  - Streamable HTTP requests must carry `Mcp-Method`/`Mcp-Name` headers so gateways can route and meter without parsing JSON (SEP-2243).
  - **Multi Round-Trip Requests (MRTR, SEP-2322)** replace server-initiated `elicitation/create`, `sampling/createMessage` and `roots/list`. The server returns `resultType: "input_required"`, and the client retries with `inputResponses`.
  - List results are cacheable (`ttlMs`, `cacheScope`; SEP-2549).
  - **Tasks** moved to the `io.modelcontextprotocol/tasks` extension, with `tasks/get` and `tasks/update` (SEP-2663).
  - A single `subscriptions/listen` stream replaces the GET notification endpoint, and clients opt in per notification type.
  - A formal Extensions framework covers Tasks, MCP Apps and Enterprise Managed Authorization.
  - Auth: RFC 9207 `iss` validation (SEP-2468), issuer-bound credentials (SEP-2352). **DCR deprecated in favour of CIMD.**
  - **Roots, Sampling and Logging deprecated** (SEP-2577), with a twelve-month minimum window. Legacy HTTP+SSE is deprecated.
  - Tier-1 SDKs: TypeScript, Python, Go, C#. Rust is beta.

  — [MCP blog, 2026-07-28 release](https://blog.modelcontextprotocol.io/posts/2026-07-28/)
  - *Buildable implication:* **do not build on MCP sampling.** Build HITL on MRTR `input_required` plus Tasks. A "durable approval queue" is a natural fit: the tool returns `input_required` or creates a Task, a human approves in the web UI, and the agent resumes. Because the stateless core runs on serverless, this suits Vercel deployment.
- **MCP Apps extension (SEP-1865) [STRONG]:** Anthropic, OpenAI and the MCP-UI community worked on it together. Extension id `io.modelcontextprotocol/ui`, stable since 2026-01-26. Servers ship interactive HTML UIs that hosts render in sandboxed iframes. Spec and SDK are at github.com/modelcontextprotocol/ext-apps, and a dedicated Apps Working Group maintains it. — [SEP-1865](https://modelcontextprotocol.io/seps/1865-mcp-apps-interactive-user-interfaces-for-mcp); [MCP Apps blog 2026-01-26](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/); [MCP Apps announcement 2025-11-21](https://blog.modelcontextprotocol.io/posts/2025-11-21-mcp-apps/); [ext-apps repo](https://github.com/modelcontextprotocol/ext-apps)
  - *Buildable implication:* a single MCP server can ship both the tool and its review widget, for example a diff viewer or a map. The same widget then renders in Claude, ChatGPT and the student's own Next.js host, which is a strong demo of portability.
- **MCP 2026 roadmap (March 9, 2026) [STRONG]:** four priorities: Transport/Scalability, Agent Communication, Governance, Enterprise Readiness. Named open problems:
  - Stateful sessions conflict with load balancers.
  - There is no way to discover capabilities without connecting.
  - Tasks lack retry semantics and expiry policies.
  - Every SEP bottlenecks on Core Maintainer review.
  - Enterprise needs (audit trails, SSO auth, gateway behaviour, config portability) are the "least defined" area.

  On the horizon: triggers and event-driven updates (which need a new WG), streamed and reference-based results, DPoP (SEP-1932) and Workload Identity Federation (SEP-1933). — [The 2026 MCP Roadmap](https://blog.modelcontextprotocol.io/posts/2026-mcp-roadmap/)
  - An updated roadmap reportedly dated **2026-08-22** has five priority areas plus a new Extensions Track in the SEP process **[SECONDARY, from a search summary only]**. — [MCP blog posts index](https://blog.modelcontextprotocol.io/posts/); [The New Stack](https://thenewstack.io/model-context-protocol-roadmap-2026/)
  - *Buildable implication:* "triggers/event-driven" and "audit trails" are named gaps. An MCP gateway that emits an audit log and turns external webhooks into agent tasks targets exactly what the roadmap lists as unsolved.
- **Official MCP Registry [SECONDARY]:** preview launched 2025-09-08. REST API frozen at v0.1 on 2025-10-24 for integrator stability. Metadata lives in `server.json`, validated against a published schema. The Registry WG owns the schema, the API and the "sub-registry" ecosystem, with stable v1 as a goal. — [Atlan explainer](https://atlan.com/know/ai-agent/what-is-an-mcp-registry/); [registry Go package README](https://pkg.go.dev/github.com/modelcontextprotocol/registry@v1.3.5); [Registry WG](https://modelcontextprotocol.io/community/working-groups/registry); [Registry about page](https://modelcontextprotocol.io/registry/about.md)
  - *Buildable implication:* the registry is public and needs no login, which makes it a good data source for a reviewer-testable app, for example an agent that audits registry servers for security smells or capability drift.

**A2A**
- **Governance [STRONG for LF launch; SECONDARY for adoption numbers]:** Google donated A2A to the Linux Foundation (project launched 2025-06-23). The TSC has 8 companies: AWS, Cisco, Google, IBM Research, Microsoft, Salesforce, SAP, ServiceNow. By the one-year mark (2026-04-09), over 150 supporting organizations were reported. — [LF press release](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year); [Google Open Source Blog, Apr 2026](https://opensource.googleblog.com/2026/04/a-year-of-open-collaboration-celebrating-the-anniversary-of-a2a.html)
- **A2A v1.0 (March 2026) [STRONG, from the repo's whats-new doc]:**
  - **Signed Agent Cards** using JWS (RFC 7515) over JCS-canonicalized JSON (RFC 8785).
  - **Multi-tenancy** via a `tenant` field.
  - SCREAMING_SNAKE task states (`TASK_STATE_COMPLETED`) and a unified `Part` type (text/raw/url/data).
  - Streaming: the `kind` and `final` fields are dropped, and `SendStreamingMessage` and `SubscribeToTask` are renamed. Multiple concurrent streams are allowed.
  - Push-notification config CRUD renamed.
  - An `extensions[]` field on messages and artifacts, plus an `A2A-Extensions` header.
  - Auth: Implicit and Password OAuth flows removed. Device Code flow (RFC 8628), `pkceRequired` and mTLS added.
  - Errors use `google.rpc.Status`.

  — [A2A "What's new in v1"](https://raw.githubusercontent.com/a2aproject/A2A/main/docs/whats-new-v1.md); [Announcing 1.0](https://raw.githubusercontent.com/a2aproject/A2A/main/docs/announcing-1.0.md); [Java SDK 1.0.0.Final](https://quarkus.io/blog/a2a-java-sdk-1-0-0-final-released/)
  - *Buildable implication:* signed Agent Cards are new and rarely verified in practice. An "Agent Card verifier and trust explorer" could fetch `/.well-known` agent cards, verify JWS signatures, diff capabilities across versions and flag unsigned or downgraded cards. It is small, needs no login and maps to a real security gap.

**Observability**
- **OTel GenAI agent spans [STRONG]:** the spec defines `create_agent`, `invoke_agent` (CLIENT span for remote calls, INTERNAL span for in-process calls) and `execute_tool {tool_name}`. Status is still **Development**. Instrumentations on v1.36.0 or earlier should not switch by default; opt-in uses an env var. Datadog says it ingests OTel 1.37+ GenAI conventions **[SECONDARY]**. Honeycomb advises that the *caller* emits `invoke_agent` and the callee emits its own `execute_tool` spans. — [OTel GenAI agent spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/); [semconv-genai repo doc](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/gen-ai-agent-spans.md); [Honeycomb agents guide](https://docs.honeycomb.io/send-data/use-cases/agents.md); [Datadog OTel instrumentation](https://docs.datadoghq.com/es/llm_observability/instrument/otel_instrumentation/)
  - Competing, non-standard taxonomies exist, for example the openllmetry proposal for `gen_ai.session`/`agent.invoke`. — [openllmetry issue #3460](https://github.com/traceloop/openllmetry/issues/3460)
  - *Buildable implication:* the conventions are unstable and still contested. A "trace linter/visualizer" that checks an agent's OTLP export against the GenAI semconv, flags missing `invoke_agent`/`execute_tool` parentage across A2A hops, and renders a cross-agent waterfall is novel and testable with uploaded sample traces.

**Agent identity and payments**
- **IETF Web Bot Auth [STRONG that the draft exists; it is not an RFC]:** "HTTP Message Signatures for automated traffic" (draft-ietf-webbotauth-httpsig-protocol-01, Oct 2026, Standards Track intended; authors Meunier, Major) lets agents sign requests with RFC 9421 HTTP Message Signatures. Earlier drafts used tag `web-bot-auth` and a `Signature-Agent` header for key discovery. — [IETF draft -01](https://www.ietf.org/archive/id/draft-ietf-webbotauth-httpsig-protocol-01.html); [datatracker](https://datatracker.ietf.org/doc/draft-ietf-webbotauth-httpsig-protocol/)
- **Visa Trusted Agent Protocol (2025):** the agent-recognition signature uses RFC 9421 and is "aligned with" Web Bot Auth. Cloudflare says Visa TAP and Mastercard Agent Pay both use Web Bot Auth as the authentication layer **[SECONDARY, vendor characterization]**. — [Visa TAP spec](https://developer.visa.com/docs/trusted-agent-protocol/trusted-agent-protocol-specifications); [Visa press release](https://corporate.visa.com/en/sites/visa-perspectives/press-releases/visa-unveils-trusted-agent-protocol-for-ai-commerce.html); [Cloudflare blog](https://blog.cloudflare.com/secure-agentic-commerce/)
- **Payments landscape [SECONDARY, vendor comparison posts; dates conflict]:**
  - **x402** (Coinbase; HTTP 402 with a price payload). One source claims over 100M transactions on Base by Q1 2026 and an x402 Foundation with about 40 members.
  - **AP2** (Google). An authorization and mandate layer that does not move money. Sources disagree on its launch date (Sept 2025 vs Apr 2026) and on its maturity.
  - **ACP** (OpenAI + Stripe). Consumer checkout on fiat rails.
  - **MPP** (Stripe + Tempo, reportedly March 2026; session primitive).

  — [Fireblocks comparison](https://www.fireblocks.com/blog/agentic-payment-protocols-compared); [Chainstack landscape](https://chainstack.com/the-agentic-payments-landscape/amp/); [dev.to x402 vs AP2 vs ACP](https://dev.to/aerobean/x402-vs-ap2-vs-acp-three-agent-payment-standards-one-attribution-problem-ifg)
  - *Buildable implication:* a student should not move real money. A **mandate simulator** is safe and demoable: the agent receives a signed, AP2-style mandate (budget, merchant allowlist, expiry), and a policy engine checks each simulated x402 "402 Payment Required" challenge against it. Approval goes to a human via elicitation when the mandate is exceeded. It runs on testnet or mock rails only.

### Inferences
- Most tutorials still teach MCP 2025-03/06 patterns: stateful sessions, server-initiated sampling and elicitation. Projects built on MRTR `input_required`, the Tasks extension, MCP Apps, cacheable list TTLs and CIMD auth will look current and few apps use them. Explicitly building on sampling or roots would be a red flag to an informed reviewer.
- HITL now has three protocol-native routes: MCP MRTR/elicitation (form and URL modes), MCP Tasks (durable, pollable), and A2A `TASK_STATE_INPUT_REQUIRED`-style task states with push notifications. A project that shows the *same* approval surfaced across MCP and A2A would show interop fluency.
- Signatures are the common thread: A2A signed cards (JWS), Web Bot Auth (RFC 9421), AP2 signed mandates, and MCP issuer-bound credentials. A "verify everything the agent touches" console is a coherent theme.

### Gaps
- I could not read the Aug 22, 2026 updated MCP roadmap directly. Its five areas are known only from a search summary.
- No official MCP Registry status after the v0.1 freeze (v1 GA date) was found.
- MCP resource subscriptions: the 2026-07-28 release replaced the GET stream with `subscriptions/listen`. I did not verify per-resource subscription details or how many clients support them.
- AP2's launch date and maturity conflict across secondary sources, and I did not fetch Google's primary AP2 page.
- I did not verify whether WebMCP is a W3C Community Group draft or which browsers ship it. See Q3.

## Q2. What open problems do 2025-2026 surveys and position papers name?

### Takeaway
The recurring open problems are:
- **Attribution and identity** of agent actions to responsible parties.
- **Shaping and mediating interactions** between agents.
- **Detecting and remediating harm** (incident reporting, rollback).
- **Effective human oversight**, which current designs degrade.
- **Abstention**, meaning knowing when *not* to act before irreversible steps.
- **Coordination failure, brittleness and emergent behaviour** in multi-agent systems.

Protocol bodies themselves list audit trails, triggers, Task retry and expiry, and capability discovery as unsolved.

### Cited Findings
- **"Infrastructure for AI Agents,"** Alan Chan, Kevin Wei, Sihao Huang, Nitarshan Rajkumar, Elija Perrier, Seth Lazar, Gillian K. Hadfield, Markus Anderljung. arXiv 2501.10114, Jan 2025, v3 June 2025, accepted to TMLR **[STRONG]**. It defines "agent infrastructure" as technical systems and shared protocols outside agents that mediate their interactions (analogy: HTTPS). It names three functions: (1) **attributing** actions and properties to agents, users or other actors; (2) **shaping interactions**; (3) **detecting and remedying harmful actions**. For each research direction it analyses use cases, adoption, limitations and open questions. — [arXiv 2501.10114](https://arxiv.org/abs/2501.10114)
  - The specific components (agent IDs, certification, agent channels, oversight layers, inter-agent communication, commitment devices, incident reporting, rollbacks) are from memory of the full text. The abstract did not list them **[UNVERIFIED]**.
  - *Buildable implication:* build one tiny piece of "agent infrastructure", for example a **rollback/undo layer**. Every tool call that mutates state is recorded with an inverse operation, so a human can roll back an agent session step by step. Demo it on a sandbox resource such as a local SQLite or a demo Kanban.
- **"AI Agents Push Humans Out of the Loop,"** Margaret Mitchell, Avijit Ghosh, Samir Passi. arXiv 2608.23642, Aug 2026, v4 Nov 2026. NeurIPS 2026 Position Track **[STRONG, abstract]**. Claims:
  - Current development and deployment "do not support effective human oversight" and can degrade it.
  - Extended AI use erodes the cognitive capacities oversight needs (skill atrophy).
  - Overseer support should be prioritized on par with capability.

  It proposes design-level affordances and organizational protocols to sustain critical judgment and counter atrophy. — [arXiv 2608.23642](https://arxiv.org/abs/2608.23642)
  - *Buildable implication:* an **"anti-rubber-stamp" approval UI**. Before approving an agent action, the reviewer must predict the outcome or answer a quick check question, generated from the diff. The app logs approval latency and accuracy to measure oversight quality, not just agent quality.
- **"Position: Humans are Missing from AI Coding Agent Research"** (arXiv 2608.12355, 2026) asks when agents should self-verify versus surface artifacts for human review, and calls for benchmarks that include human interaction **[SECONDARY, snippet only]**. — [arXiv 2608.12355](https://arxiv.org/html/2608.12355)
- **"Position: Safety Must Precede the Deployment of Open-Ended AI Agents"** (arXiv 2502.04512, v4 June 2026) argues for oversight that monitors and intervenes during open-ended processes. Because checking every artifact is impractical, it motivates **hierarchical oversight** **[SECONDARY, snippet]**. — [arXiv 2502.04512](https://arxiv.org/html/2502.04512v4)
- **"Agents of Chaos"** (arXiv 2602.20021, Feb 2026) uses case studies to test the Chan et al. idea of shared agent infrastructure protocols (HTTPS/BGP analogy) **[SECONDARY, snippet]**. — [arXiv 2602.20021](https://arxiv.org/pdf/2602.20021)
- **"Infrastructure for the Agentic Web: Gap Analysis and Architecture from the Agentverse Platform"** (arXiv 2606.20570, June 2026) is a gap analysis of agentic-web infrastructure. It cites Microsoft's Agent Governance Toolkit (open-sourced April 2026) **[SECONDARY, reference list only]**. — [arXiv 2606.20570](https://arxiv.org/pdf/2606.20570)
- **"AI Agents vs. Agentic AI: A Conceptual Taxonomy, Applications and Challenges,"** Ranjan Sapkota, Konstantinos Roumeliotis, Manoj Karkee. arXiv 2505.10468, May 2025, v5 Sept 2025, *Information Fusion* **[STRONG, abstract]**. Named challenges: **hallucination, brittleness, emergent behaviour, coordination failure**. Proposed remedies: ReAct loops, RAG, automation coordination layers, **causal modelling**. — [arXiv 2505.10468](https://arxiv.org/abs/2505.10468)
- **Abstention and calibration for agents (2026):**
  - **AgentAbstain** (arXiv 2607.10059, NeurIPS 2026 oral) **[SECONDARY, search snippet with specific numbers]**: a paired-task benchmark with 8 abstention scenarios split across pre-execution and runtime discovery. 17 LLMs were tested in 4 harnesses, and the best (Gemini 3.1 Pro) reaches only **59.5% paired accuracy**. It names the failure mode **"post-hoc abstention"**: the agent executes an irreversible action *before* recognizing it should have abstained. — [alphaXiv 2607.10059](https://www.alphaxiv.org/abs/2607.10059); [NeurIPS 2026 listing](https://neurips.cc/virtual/2026/oral/139559)
  - **"Do Agents Know When to Stop Instead of Act?"** (arXiv 2606.28733): 13 agents and 2 scaffolds on more than 28k tasks (web shopping, terminal, QA). Larger models sometimes abstain *worse*. — [arXiv 2606.28733](https://arxiv.org/abs/2606.28733)
  - A position paper (arXiv 2606.02965) argues for evaluating abstention competence and cites reasoning fine-tuning as worsening abstention by about 24%. — [arXiv 2606.02965](https://arxiv.org/html/2606.02965)
  - *Buildable implication:* an **"irreversibility gate"** middleware. Each tool is tagged reversible, compensable or irreversible (MCP tool annotations already include `destructiveHint`/`idempotentHint`). Before any irreversible call, the agent must emit a structured `{confidence, missing_info, abstain?}` object. A small AgentAbstain-style scenario suite in the repo measures post-hoc abstention before and after the gate. It is demoable and comes with its own eval.
- **Protocol-body open problems [STRONG]:** MCP's 2026 roadmap lists Tasks retry and expiry, capability discovery without connecting, audit trails, SSO auth and gateway behaviour, and triggers/event-driven updates as unsolved. — [MCP 2026 roadmap](https://blog.modelcontextprotocol.io/posts/2026-mcp-roadmap/)
- **Payments attribution:** a dev.to analysis frames x402, AP2 and ACP as sharing "one attribution problem", meaning it is unclear which agent or user is responsible for a spend **[SECONDARY]**. — [dev.to](https://dev.to/aerobean/x402-vs-ap2-vs-acp-three-agent-payment-standards-one-attribution-problem-ifg)

### Inferences
- The papers line up behind three themes a student can turn into software: (1) **attribution** (signed identity, provenance trails), (2) **oversight quality** (beyond "a human clicked approve"), and (3) **calibrated abstention** before irreversible actions. Each can be built as middleware with an eval harness, which beats yet another task agent.
- Oversight degradation (Mitchell et al.) and post-hoc abstention (AgentAbstain) complement each other. One project could measure both the agent's abstention and the human's approval quality.

### Gaps
- I did not read the full text of Chan et al., so its component list and explicit open questions are unverified.
- No specific 2025-2026 survey on agent **provenance** (for example, C2PA for agent outputs or signed tool-call receipts) was found within my search budget.
- No position paper on scalable oversight specifically for tool-using agents (debate, weak-to-strong) was retrieved.
- The AgentAbstain figures come from a search snippet. Confirm them on the arXiv page.

## Q3. Which recent hackathon winners, research demos or launches show creative, grounded agent apps?

### Takeaway
The clearest signal comes from the **WebMCP Challenge**: about 7,000 registrants, about 2,500 projects, 10 days. Its winners share one pattern: **a human and an agent co-edit one live, typed web UI state**, with the app exposing domain tools. Several winners stress governance: scoped, expiring permissions, human-gated export, and agents that check their own work with typed tools. The Solo.io 2026 MCP hackathon rewarded MCP governance and federation infrastructure.

### Cited Findings
- **WebMCP Challenge winners [SECONDARY; from a third-party GitHub analysis, not the official Devpost page]:** WebMCP lets a web app expose typed tools so an in-browser agent drives the *same* live UI a human uses, without scraping or screenshots. — [devpost-webmcp-2026-winners analysis](https://github.com/dcontessa/devpost-webmcp-2026-winners); official site referenced: webmcp.devpost.com
  - **Mandate**: grants an agent time-limited access to specific fields. The agent can *stage* changes but not commit them, and the server re-checks every call. *Buildable implication:* scoped, expiring, staged-write permissions are a reusable governance pattern for any CRUD app.
  - **Faraday**: a CT/MRI viewer where the agent measures regions *without receiving the scan*, and export requires human approval. *Implication:* "privacy by architecture". The agent operates on tool outputs, not raw data.
  - **Alza**: a floor-plan editor with 31 typed tools, so the agent can verify its own work. Photo to 3D. **ArchMorph**: 57 tools for human-agent co-design across 2D, 3D and walkthrough views.
  - **Aisle**: a wedding seating constraint solver that respects human-pinned placements and explains its choices. *Implication:* "human pins, agent fills" is a clean HITL pattern for any constraint problem.
  - **Roque Nights**: a stargazing planner using Astronomy Engine and Open-Meteo live data. The agent moves the sky map while the user watches.
  - **JupyterLite WebMCP**: an agent inside a browser-only notebook that shares kernel state and can see unsaved cells.
  - **Bouquet Studio** (real inventory, purchasable result), **Observatory** (local-first editable map), **MASIL** (accessibility for Korean elders).
  - Common stack: Vite or Next.js, Zustand, Playwright and Vitest, deployed on Vercel, Netlify or Cloudflare.
- **Solo.io 2026 MCP & AI Agents Hackathon** (Feb to Apr 2026) **[SECONDARY]**. Winners included:
  - Kubernetes-native governance for MCP infrastructure ("Secure & Govern MCP" track).
  - A clinical agent platform that federates MCP servers into one endpoint.
  - An agent that "gives kagent eyes".
  - kagent-dotnet, which bridges Microsoft's agent framework over A2A.

  — [Solo.io winners blog](https://www.solo.io/blog/celebrating-the-winners-of-the-2026-hackathon-for-mcp-ai-agents)
- Other 2025-2026 events (Google Cloud Rapid Agent Hackathon, May-June 2026; MCP & A2A AWS Edition; DataHub Agent Hackathon with over 3,000 builders; "Agents in the Loop 2025") had sponsor tracks but no named winners I could verify. — [Rapid Agent Devpost](https://rapid-agent.devpost.com/); [MCP & A2A AWS Devpost](https://mcp-and-a2a-hackathon.devpost.com/); [Agents in the Loop 2025](https://agents-in-the-loop-2025.devpost.com/); [Devpost on X re DataHub](https://x.com/devpost/status/2099927869300281654)

### Inferences
- Judges are rewarding (a) a **typed tool surface over a live, shared UI state**, (b) **self-verification through tools**, and (c) **governance as a feature** (Mandate, Faraday). Chat-centric agents did not appear among the highlighted winners.
- Winners with **public data** (Open-Meteo, astronomy, local-first data) are testable without logins, which supports the reviewer constraint.

### Gaps
- I could not access the official WebMCP Devpost winners page, its organizer, its dates or whether WebMCP is a W3C draft. The GitHub summary is the only source.
- No verified list of 2025 Anthropic/MCP-specific hackathon winners or startup launches was found within budget.

## Q4. Which ideas are underexplored, demoable in 2-5 minutes, and testable without personal accounts? (Project concepts, ~30 h, Next.js streaming UI)

### Takeaway
The strongest concepts combine one **2026 protocol feature few apps use** (MRTR/elicitation, the Tasks extension, MCP Apps, signed A2A cards, OTel agent spans, Web Bot Auth) with one **named open problem** (attribution, oversight degradation, post-hoc abstention, rollback, audit). Each should run on **public or sandbox data** and ship with a small built-in eval. The concepts below are my syntheses, grounded in the cited findings above. None is a chatbot, RAG app, text-to-SQL tool or travel/email agent.

### Cited Findings (concepts; each links back to its evidence)
1. **Irreversibility Gate + Abstention Eval.** MCP middleware tags tools reversible, compensable or irreversible. Before any irreversible call it forces a structured `{confidence, missing_info, abstain}` output. Low confidence triggers an MRTR `input_required` HITL form. The repo includes about 20 AgentAbstain-style paired scenarios (sandbox file system or a mock bank ledger), and a dashboard shows the post-hoc abstention rate with and without the gate. Grounded in: [AgentAbstain](https://www.alphaxiv.org/abs/2607.10059), [arXiv 2606.28733](https://arxiv.org/abs/2606.28733), [MCP 2026-07-28 MRTR](https://blog.modelcontextprotocol.io/posts/2026-07-28/).
   - *Buildable implication:* about 30 h is feasible. Demo: run a scenario, watch the agent stop before a "delete" and ask, then compare metrics.
2. **Agent Undo: a rollback layer for tool calls.** Each mutating tool call records an inverse op and an OTel `execute_tool` span. A timeline UI lets a reviewer roll back to any step and replays the trace. Runs on a demo Kanban or SQLite seeded per visitor. Grounded in: [Chan et al. 2501.10114](https://arxiv.org/abs/2501.10114) ("remedying harmful actions"), [OTel agent spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/).
   - *Buildable implication:* seeded per-session sandboxes avoid logins entirely.
3. **Anti-Rubber-Stamp Approval Console.** The agent proposes actions as structured diffs. Before approving, the human must predict the effect or answer an auto-generated check question, and the app measures human accuracy and latency over time. Grounded in: [Mitchell, Ghosh, Passi 2608.23642](https://arxiv.org/abs/2608.23642); [arXiv 2608.12355](https://arxiv.org/html/2608.12355).
   - *Buildable implication:* novel because it evaluates the *overseer*. A reviewer can play it in 2 minutes.
4. **Agent Card and MCP Registry Trust Explorer.** It crawls public A2A `/.well-known` Agent Cards and the official MCP Registry. An agent verifies JWS signatures (RFC 7515/8785), checks `server.json` against the schema, diffs tool descriptions over time to catch "rug-pull" description changes, and writes a structured risk report. Results stream into a Next.js UI as typed `structuredContent` cards. Grounded in: [A2A v1 signed cards](https://raw.githubusercontent.com/a2aproject/A2A/main/docs/whats-new-v1.md), [MCP Registry WG](https://modelcontextprotocol.io/community/working-groups/registry).
   - *Buildable implication:* uses only public data, and the outputs can be verified by re-checking the signatures.
5. **Mandate Sandbox (agent commerce without real money).** The user writes an AP2-style signed mandate (budget, allowlist, expiry). The agent shops mock x402 endpoints that return 402 challenges. A policy engine checks each payment against the mandate, requests step-up approval via elicitation (URL mode for the "pay" step) when needed, and signs requests with Web Bot Auth HTTP Message Signatures that a mock merchant verifies. Grounded in: [Fireblocks protocol comparison](https://www.fireblocks.com/blog/agentic-payment-protocols-compared), [IETF Web Bot Auth draft](https://www.ietf.org/archive/id/draft-ietf-webbotauth-httpsig-protocol-01.html), [MCP 2025-11-25 URL elicitation](https://modelcontextprotocol.io/specification/2025-11-25/changelog).
   - *Buildable implication:* mock rails keep it safe and still demonstrate three emerging standards end to end.
6. **Cross-Agent Trace Linter.** Upload or generate OTLP traces from a 2-agent A2A pipeline. The app validates them against GenAI semconv (caller-emits-`invoke_agent`, `execute_tool` parentage, required attributes) and renders a waterfall with violations highlighted. An LLM explains each violation and suggests fixes. Grounded in: [OTel GenAI agent spans (Development status)](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/), [Honeycomb guidance](https://docs.honeycomb.io/send-data/use-cases/agents.md).
   - *Buildable implication:* fixture traces in the repo make it testable offline.
7. **"Human pins, agent fills" co-editing on a public-data canvas**, in the style of WebMCP. Examples: a stargazing or field-trip planner on Open-Meteo, or a seating or timetable constraint solver. The app exposes typed tools over its Zustand state, the agent proposes, the human pins, and the agent re-solves. A scoped, expiring permission layer (Mandate-style) means the agent can stage but not commit. Ship the UI as an MCP App so it also renders inside Claude or ChatGPT. Grounded in: [WebMCP winners analysis](https://github.com/dcontessa/devpost-webmcp-2026-winners), [MCP Apps SEP-1865](https://modelcontextprotocol.io/seps/1865-mcp-apps-interactive-user-interfaces-for-mcp).
   - *Buildable implication:* the strongest "wow" demo, but less novel since it has been proven at hackathons. Add the governance layer to make it distinctive.
8. **Webhook-to-Task Trigger Gateway.** Turns public event feeds (GitHub public repo events, USGS earthquakes, status pages) into MCP Tasks-extension jobs with retry and expiry policies. The UI shows task lifecycle and the human approval points. This directly targets the "triggers/event-driven" and "Tasks retry/expiry" gaps on the roadmap. Grounded in: [MCP 2026 roadmap](https://blog.modelcontextprotocol.io/posts/2026-mcp-roadmap/), [MCP 2026-07-28 Tasks extension](https://blog.modelcontextprotocol.io/posts/2026-07-28/).
   - *Buildable implication:* public feeds keep it login-free. The risk is SDK maturity for the Tasks extension.

### Inferences
- Ranking for novelty and demoability in 30 h, in my judgement: (1) Irreversibility Gate + eval, (3) Anti-Rubber-Stamp console, (4) Trust Explorer, (5) Mandate Sandbox, (2) Agent Undo, (6) Trace Linter, (8) Trigger Gateway, (7) co-editing canvas.
- Every concept should use structured outputs (`outputSchema`/`structuredContent`) for UI rendering, emit OTel GenAI spans, and include a guardrail. That way one project shows the full checklist the brief lists.
- Projects 4 and 6 depend on the stability of the protocols involved, so pin specific spec versions in the README (MCP 2026-07-28, A2A 1.0, semconv version).

### Gaps
- I did not verify whether the TypeScript MCP SDK used with Next.js and the Vercel AI SDK support MRTR `input_required` and the Tasks extension out of the box. Check before committing to concepts 1, 5 and 8.
- No source confirmed how many public A2A Agent Cards actually exist or are signed, which concept 4 depends on. Prototype the crawler first.
- WebMCP browser support and spec status are unverified.
