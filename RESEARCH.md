# RESEARCH

## Question

How can a company research assistant reduce hallucination risk without turning into an expensive, opaque multi-agent system?

## Sources read

1. Patrick Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks" (2020): https://arxiv.org/abs/2005.11401
2. Potsawee Manakul, Adian Liusie, Mark J. F. Gales, "SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models" (2023): https://arxiv.org/abs/2303.08896
3. LangGraph Interrupts documentation: https://docs.langchain.com/oss/python/langgraph/interrupts
4. OWASP Top 10 for LLM Applications, prompt-injection framing: https://owasp.org/www-project-top-10-for-large-language-model-applications/

## Synthesis

RAG is the right basic shape for company research because the model's parametric memory is stale and unverifiable. Lewis et al. argue for combining model generation with retrieved non-parametric memory; for this project, that maps naturally to Tavily search plus synthesis. But retrieval alone does not guarantee truth. Bad, stale, irrelevant, or adversarial snippets can still flow into the model.

SelfCheckGPT's core idea is that factual claims tend to be more stable across samples while hallucinated claims are less consistent. I adapted that intuition from "consistency across model samples" to "agreement across retrieved sources." This is not the same method, but the underlying judgment is similar: unsupported claims deserve lower confidence than claims that independently recur.

LangGraph's interrupt documentation directly shaped the clarification fix. The baseline used an interrupt but resumed it as a normal new input. The docs state that resumed input should be passed with `Command(resume=...)` and the same `thread_id`; this became one of the core correctness fixes.

OWASP's LLM guidance influenced the treatment of search snippets as untrusted content. A research assistant reads arbitrary web text, which is exactly where indirect prompt injection can appear. I do not think prompt wording alone "solves" prompt injection, but labeling retrieved text as untrusted, sanitizing it, and limiting downstream authority are pragmatic improvements.

## My point of view

For this repo, the best frontier feature is not a smarter-sounding agent. It is a more inspectable evidence path. Cross-source agreement gives the system a groundedness signal that is cheap, deterministic, and easy to test. It will miss paraphrases and subtle contradictions, but it creates the right seam for future semantic verification.

## Disagreements and caveats

- RAG is often presented as a hallucination fix. I disagree with that framing; it is only an evidence supply mechanism unless the system checks evidence quality.
- Self-consistency can create false confidence when sources copy each other. Future work should de-duplicate domains and identify syndicated content.
- Prompt-injection mitigations based only on instructions are weak. The system should also limit tool authority, isolate untrusted content, and avoid executing retrieved instructions.

## What I would research next

- Lightweight entailment models for claim/source verification.
- Source independence detection for copied press releases and syndicated news.
- Evaluation methods that compare final answers against source-supported atomic claims.
