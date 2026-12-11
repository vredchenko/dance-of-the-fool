# Machine translation of Ukrainian literature: ideas

> Working notes from November 2025, moved here from
> [issue 2](https://github.com/vredchenko/dance-of-the-fool/issues/2). They came out of
> a research conversation with an AI assistant and have not been re-checked since:
> figures, dates and claims about models are as they stood then. The published
> translation was made in Claude Code sessions; these notes explored what a
> purpose-built system might look like. Index of all notes: [`docs/README.md`](README.md).
>
> The issue also carried a longer research file as an attachment:
> [Ukrainian_AI_Translation_Research.md](https://github.com/user-attachments/files/23505785/Ukrainian_AI_Translation_Research_29b42175469740e5b2a1c74baafedaf9.md).

The question: how to find, build or train an AI that translates Ukrainian literary works
into English well, and at scale.

## Where off-the-shelf models stood

- ChatGPT was reported at about 91% accuracy on Ukrainian legal documents, but literary
  translation needs different skills.
- Studies showed GPT-3.5 translating Ukrainian poetry (Ivan Franko) with mixed quality.
- General-purpose models struggle with literary nuance, cultural context and style.

## Approaches

### 1. Fine-tune an existing model (the recommendation at the time)

Quickest route to good results.

- **Base models to consider:** MamayLM (a Ukrainian model from 2024), mT5 or mBART for
  multilingual work, OpenAI models via API fine-tuning, open-source OPUS-MT.
- **Strategy:** start with as few as 32 high-quality parallel examples (recent research
  suggested this can work), focus on a literary corpus, and build on existing
  Ukrainian-English parallel corpora.

### 2. Build a custom model

Most control, most specialised.

- Transformer encoder-decoder models.
- Neural machine translation with attention.
- Hybrids of rule-based and neural methods.

### 3. Hybrid human and AI

Highest quality.

- AI produces the first draft; literary translators refine it.
- AI handles volume, people protect the artistry.
- A quality-assurance workflow around both.

## Data

**Existing parallel corpora with Ukrainian:**

- A Ukrainian-English folktale corpus (2024).
- ParaRook||DE-UK, a German-Ukrainian corpus of 58 twentieth-century fiction texts.
- An English-Ukrainian corpus of IT texts.
- A multilingual corpus with Ukrainian fiction and medical texts.

**Ways to collect more:**

- Gather existing translations of the classics (Shevchenko, Franko, Ukrainka).
- Build a new parallel corpus from public-domain works.
- Partner with Ukrainian publishers for contemporary works.
- Crowdsource translations from bilingual literary experts.

## Training pipeline

1. Data collection and cleaning
2. Corpus alignment, at sentence or paragraph level
3. Preprocessing: tokenisation, normalisation
4. Model selection and architecture
5. Training with literary objectives
6. Evaluation, automatic and human
7. Iterative refinement

## Evaluation

- **Automatic:** BLEU, METEOR, BERTScore.
- **Human:** fluency, adequacy, literary quality, cultural fidelity.
- **Literary:** rhythm, rhyme (for poetry), consistency of narrative voice.

## Scaling

- **Infrastructure:** cloud training (AWS, Google Cloud, Azure), GPU clusters, an API for
  production use.
- **Quality assurance:** multi-stage review, validation by literary experts, continuous
  learning from feedback.

## A phased plan

| Phase | Horizon | Work |
|-------|---------|------|
| 1. MVP | 3–6 months | Collect existing Ukrainian-English literary parallel texts; fine-tune GPT-4 or similar on them; test on sample works and gather expert feedback. |
| 2. Specialise | 6–12 months | Build a larger curated literary corpus; train a custom NMT model for literary translation; add human-in-the-loop QA. |
| 3. Scale | 12+ months | Deploy with API access; learn continuously from user feedback; extend to other genres and periods. |

## What matters most

- Quality of training data over quantity.
- Literary experts involved throughout.
- Cultural sensitivity in translation choices.
- Iteration driven by real use.
- A hybrid that pairs AI efficiency with human artistic judgement.

The most promising route was judged to be fine-tuning an existing model on carefully
curated Ukrainian literary texts, then building toward a specialised system as data and
expertise accumulate.

## Ukrainian models and the wider ecosystem

### MamayLM (INSAIT)

The most capable open Ukrainian model at the time. Details, hardware requirements and
licensing are in [`MAMAYLM_RESEARCH.md`](MAMAYLM_RESEARCH.md); the deployment guides are
[`KAGGLE_MAMAYLM_SETUP.md`](KAGGLE_MAMAYLM_SETUP.md) and
[`RUNPOD_COST_CALCULATOR.md`](RUNPOD_COST_CALCULATOR.md). In brief:

- v1.0 was described as the first open multimodal Ukrainian LLM (text and images).
- Reported to outperform models five times its size on Ukrainian tasks, and GPT-4 mini on
  Ukrainian-specific topics.
- 4B and 12B parameter versions, runnable on a single GPU; trained on 75B tokens of
  Ukrainian and English.
- Free on Hugging Face. Built by INSAIT (Sofia University, Bulgaria) in coordination with
  Ukraine's Ministry of Digital Transformation.

### The national Ukrainian LLM

- A partnership between the Ministry of Digital Transformation and Kyivstar.
- First version expected in December 2025; open-source frameworks, no direct government
  funding.
- Focus: Ukrainian dialects, legal and educational terminology, historical context.
- Intended uses: the Diia digital assistant, legal analysis, personalised education.

### Government programmes

- **Diia.AI**, presented as the first national AI assistant.
- **AI Factory**, national sovereign infrastructure for AI development.
- **WINWIN AI Center of Excellence**, a strategic AI hub.
- A stated goal of being among the top three countries for AI integration by 2030.

### Companies and institutions

- **Grammarly** (Ukrainian-founded) published UA-GEC, a Ukrainian grammatical
  error-correction dataset.
- **Kyivstar** leads the national LLM work.
- **DataRoot Labs, Intellias, MobiDev**: large AI development firms.
- Tech hubs in Kyiv, Lviv, Kharkiv and Dnipro; about 307,000 tech professionals, up from
  75,000 in 2014.
- Research: Lviv Polytechnic (contributing to the national LLM), the Ukrainian Catholic
  University, the Kyiv School of Economics AI Lab.

### NLP resources

- **UA-GEC 2.0**, Grammarly's error-correction dataset.
- The **Ukrainian-English folktale corpus**, for cultural translation.
- The **German-Ukrainian literary corpus** mentioned above.
- **Spivavtor**, an instruction-tuned Ukrainian text-editing model.
- **lang-uk**, a community initiative for Ukrainian NLP resources.

### Options for a literary translation project

- Start with MamayLM v1.0: available now, can be fine-tuned.
- Wait for the national LLM.
- Collaborate with Ukrainian institutions, several of which were looking for contributors.
  Reach them through their own sites rather than addresses copied here, which go stale.

Why these models were attractive for this book: they were trained with Ukrainian cultural
context, dialects and regional variants, and Ukrainian literary heritage in view.
