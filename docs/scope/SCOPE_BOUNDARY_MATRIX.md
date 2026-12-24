# Scope Boundary Matrix

Classification rule: a component belongs to the scope whose completion
criteria require it. Shared technology does not merge scopes; production
(Scope A) must never depend on experimental (B) or commercial (C) outcomes.

| Component | Scope | Rationale |
|---|---|---|
| Financial formula/metric verification, golden references | A | Correctness of the FYP product (FR-4, O3, O9) |
| 8 risk rules, thresholds (D103), OBS-001 (D102) | A | FR-5/FR-6 product behaviour; internal financial decision |
| Production AI assistant, claim verifier, abstention, fallback | A | FR-11–FR-13 |
| Proposal-required evaluation (benchmark, user study, baselines) | A | O9 mandatory academic evaluation |
| RS-1 experiment, evidence-gating classifier training | B | Independent research; not required for product function |
| Frontier-model comparison beyond required baseline | B | Extended research (required baseline itself: A, D60) |
| Publication, conference/journal submission | B | Owner research objective |
| Authorized statements/prices, PSX academic permission | A | Essential data acquisition |
| Broker integration, white-label, pricing, sales | C | Commercialization |
| Licensed/paid data for commercial deployment (B2 commercial leg) | C | FYP leg (free adapters) is A |
| Web/mobile apps, Urdu/RTL, voice, accounts | A | FR-15–FR-19 product requirements |
| FR-25–FR-30 enhancements | A (proposed) | Internally adopted product scope; not yet a formal academic amendment; later milestone, RM-08 frozen here |
| Thesis, literature review, defence | A | Mandatory academic work |
| Scraping of sources that disallow it | none | Prohibited (AGENTS.md rule 6); competitor study/scraping confirmation deferred by owner |
| Buy/sell/hold advice, price prediction, trading | none | Prohibited in all scopes of this project (FR-13) |

Cross-scope dependencies removed by this record: D102/D103 and golden-fixture
verification no longer wait on supervisor approval (internal decisions, see
`../decisions/DECISION_AUTHORITY_POLICY.md`); RS-1 and broker outcomes are
removed from FYP completion criteria wherever older documents implied them.
Historical records are preserved unchanged; this matrix supersedes their
scope implications, it does not rewrite them.
