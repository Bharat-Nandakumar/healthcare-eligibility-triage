# Insurance eligibility triage (take-home)

Internal tool for an **eligibility coordinator**: load today’s **appointments**, a **contracted payer master**, and **last-check history**; normalize messy `insurance_on_file` text; apply business rules; review results in **Streamlit** (Re-check needed / OK / Unknown). All patient and payer data is **synthetic**.

---

## What we built (short)

1. **Data simulator** — seeded CSV fixtures (`scripts/generate_fixtures.py`).
2. **Payer normalization** — preprocess → exact match on catalog variations → **RapidFuzz** (WRatio ≥ 92 with margin) → **OpenAI** JSON (batched, deduped per unique string) for harder text; structured validation with **Pydantic**; one retry then fallback.
3. **Rule engine** — ordered rules 1–5, first match wins; **Unknown** if insurance cannot be mapped to any contracted payer (short-circuit before payer-dependent rules).
4. **Streamlit** — three buckets, provider + status filters, download UTF-8 CSV.

---

## Quickstart

```bash
cd dashboard-Triage
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

### Regenerate fixtures

```bash
python scripts/generate_fixtures.py --seed 42 --anchor-date 2026-05-12
```

The simulator creates three datasets: appointments, payer master, and last-check history. The simulator was designed to mimic the kinds of messy operational data seen in real front-desk eligibility workflows rather than generating perfectly clean fixtures.

The payer master contains ~40 canonical payers with plan types, high-turnover flags, and multiple real-world surface variations (abbreviations, plan-tier variants, etc.). Patient appointment data is then generated using randomized patient demographics, providers, appointment times, insurance strings, and member IDs. The insurance_on_file field intentionally includes typos, abbreviations, missing values, embedded member IDs, ambiguous payer references, and self-pay/unknown cases to exercise the normalization pipeline.

The simulator also generates last-check history records covering roughly 70% of patients. Patients are intentionally distributed across different rule scenarios such as stale eligibility checks(>30 days), payer mismatches, member id mismatches, etc as provided in the rules for eligibility check

### Run triage dashboard

```bash
# from repo root, with package installed
streamlit run streamlit_app.py
```

Copy `.env.example` to `.env` and set a real `OPENAI_API_KEY` if you want LLM fallback on ambiguous strings. If the key is missing or still the placeholder, the app runs with **deterministic + fuzzy only** (`llm_skipped` / `llm_failed` paths).

---

## Architecture (plain)

- [`load_tables`](src/eligibility_triage/load_tables.py) — reads three CSVs; left-joins **latest** history row per `patient_id`.
- [`normalize`](src/eligibility_triage/normalize.py) — maps `insurance_on_file` → `normalized_payer_code` + confidence + method (reuses [`payer_catalog`](src/eligibility_triage/payer_catalog.py) variations).
- [`llm_client`](src/eligibility_triage/llm_client.py) — OpenAI `chat.completions` with `response_format=json_object`, Pydantic `LlmBatchResponse`, **one retry** on parse/validation failure.
- [`rules`](src/eligibility_triage/rules.py) — triage status + reason.
- [`pipeline`](src/eligibility_triage/pipeline.py) — `run_pipeline(...)` glues it together; returns `(dataframe, TokenUsage, anchor_date)`.
- [`streamlit_app.py`](streamlit_app.py) — UI.

---

## Confidence threshold (rule 5) — why **0.85**

Rule 5 fires when normalization **confidence &lt; threshold** (default **0.85** in the UI slider).

- **Too high (e.g. 0.95)** — almost every fuzzy match gets a re-check; coordinators get alert fatigue.
- **Too low (e.g. 0.60)** — we trust weak matches and may mark visits **OK** when we should re-verify.

**0.85** is a middle ground: exact catalog hits are **1.0**; strong fuzzy scores (≥ 0.92 in the matcher) land **≥ 0.92** as confidence; anything shakier tends to fall below **0.85** and gets a re-check. Tune with the sidebar slider if your org prefers fewer false OKs vs fewer re-checks.

---

## Tests

The project includes lightweight unit tests for the normalization layer, rule engine, and data simulator. The tests are designed to validate the core deterministic behavior of the pipeline without making live LLM calls.

### `test_normalize.py`
Tests the payer normalization pipeline, including:
- preprocessing of messy insurance strings,
- stripping embedded member-ID-like suffixes,
- exact catalog matching,
- and fuzzy matching for typo-like payer names.

These tests ensure that common front-desk formatting noise and spelling variations can still map to the correct canonical payer without requiring the LLM.

### `test_rules.py`
Tests the eligibility triage rule engine in isolation. Each rule is tested independently, including:
- unmappable insurance → `Unknown`,
- no history / stale history,
- payer mismatch,
- member ID mismatch,
- high-turnover payer re-check logic,
- low-confidence normalization handling,
- and clean “OK” scenarios.

The tests verify that the ordered first-match-wins rule evaluation behaves as expected for different patient situations.

### `test_simulator.py`
Tests the synthetic data generator and payer catalog setup. These tests verify:
- deterministic fixture generation using the same random seed,
- expected row counts for generated CSVs,
- correct high-turnover payer configuration,
- and sufficient payer variation strings for realistic normalization testing.

This ensures that the generated datasets remain reproducible and continue exercising the intended business rules and normalization behavior.

## LLM usage and cost

- **Not** called once per appointment: we **dedupe** unique `insurance_on_file` values, then batch up to **12** strings per request ([`llm_client.py`](src/eligibility_triage/llm_client.py)).
- Default model: **`gpt-4o-mini`** (override with `OPENAI_MODEL` in `.env`).
- **Token accounting:** `run_pipeline` returns `TokenUsage` (prompt / completion / total); Streamlit shows it after each run.

**Rough cost tracking (fill in after your runs):**

| Run (describe) | Approx. input tok | Approx. output tok | Est. USD |
|----------------|-------------------|---------------------|----------|
| Example: fixture 250 rows, LLM on | (paste) | (paste) | &lt; $0.05 |

Staying under **$5** total for reviewer/demo use is expected with this design.

---

## Hours log (honest, approximate)

| Phase | Hours |
|-------|------:|
| Data simulator | ~6 |
| Normalization | ~3 |
| LLM Wiring | ~1 |
| Rule engine | ~2 |
| Tests | ~1 |
| Streamlit | ~3 |
| Readme | ~3 |
| **Total** | **~19** |


---

## Agent usage (Cursor / similar)

### Use of Cursor for the data simulator

I used Cursor to help implement and refactor the data simulator, but the core simulation logic and fixture design were human-driven. I decided that the simulator should not generate purely random rows; it should intentionally create patient scenarios that exercise the rule engine, including stale checks, payer mismatches, member ID mismatches, high-turnover payer cases, no-history patients, and valid OK cases.

I also designed the logic behind the messy `insurance_on_file` field. The idea to inject realistic front-desk noise—such as payer abbreviations, typos, embedded member IDs, missing values, self-pay strings, `??`, and ambiguous entries like `BCBSIL or United?`—was my design decision. Cursor helped translate that design into Python code, including helper functions for seeded randomness, typo generation, payer variation selection, member ID generation, and CSV writing.

In short, I used Cursor as an implementation assistant for the simulator code, while I drove the data-generation strategy, the rule-triggering scenarios, and the realism of the insurance-field messiness.

### Use of Cursor for payer normalization, rule engine, and Streamlit UI

For the payer normalization pipeline, I designed the overall hybrid approach and decision flow, while Cursor helped accelerate implementation and refactoring. The architecture choice to use deterministic normalization first (exact catalog matching), followed by fuzzy matching, and then fall back to batched LLM reasoning only for unresolved strings was my design decision. I initially didnt know what to use and after a bit of googling, learnt about RapidFuzz and decided to use it.  I also decided to deduplicate repeated insurance strings before normalization to avoid unnecessary LLM calls and reduce token usage. The ideas around ambiguity handling, conservative escalation, fuzzy-score thresholds, margin checks between competing fuzzy matches, batching unresolved strings, and separating normalization confidence from downstream operational review confidence were all intentionally designed by me. Cursor primarily helped implement the normalization helpers, RapidFuzz integration, batching logic, and OpenAI client wiring.

For the llm call, all the boiler plate code for the api call and all that repitiive code was generated by cursor, but the prompt and the proper JSON object to be returned by the llm was edited and reviewed again and again till the proper output was reached.

For the rule engine, I designed the ordered first-match-wins rule evaluation strategy based directly on the operational workflow described in the spec. The mapping between business scenarios and triage outcomes (Re-check needed / OK / Unknown), the prioritization of unmappable insurance as `Unknown`, and the reasoning strings returned for each rule were my decisions. Cursor helped implement the rule evaluation functions, dataframe application logic, and some of the boilerplate around date calculations and null handling.

For the Streamlit UI, I designed the workflow and user interactions while Cursor helped scaffold the application structure and repetitive UI code. I decided the dashboard should support filtering by provider and triage status, downloadable exports, configurable confidence thresholds, optional LLM usage, and visible token accounting for transparency. Cursor primarily accelerated the implementation of the Streamlit layout, sidebar controls, dataframe rendering, session-state handling, and export/download wiring.

---

## Least proud / future work

 - The rule engine is intentionally simple and uses a first-match-wins approach for clarity and readability, but in a real production system the business rules would likely be configurable outside the Python code so operations teams could update policies without changing application logic.

 - could make the ui more refined


---

## Tests

```bash
pytest -q
```

---

## Layout

- `src/eligibility_triage/` — package (paths, load_tables, normalize, rules, pipeline, llm_client, models, payer_catalog, simulator)
- `streamlit_app.py` — dashboard entrypoint
- `scripts/generate_fixtures.py` — fixture generator
- `data/generated/` — committed CSVs
- `.env.example` — dummy API key template


## what changed in the spec as I Implemented it

 - During implementation, I refined a few parts of the original specification to make the system more realistic and operationally safe. The largest change was around payer normalization. The original spec allowed using an LLM for normalization, but calling the LLM for every insurance string would have been unnecessarily expensive, slower, and less deterministic. I instead implemented a hybrid pipeline: exact catalog matching first, fuzzy matching second(RapidFuzz), and LLM fallback only for ambiguous or hard-to-resolve strings. I also added batching, deduplication of repeated insurance strings, structured JSON validation with Pydantic, and retry handling for malformed LLM responses to make the pipeline more production-oriented.

 - I also made an explicit design decision around ambiguity handling. For example, strings such as “BCBSIL or United?” or “UHC / Aetna” are intentionally treated conservatively instead of forcing a deterministic match. In a real eligibility workflow, a false positive payer normalization is operationally worse than escalating the row for manual review, so I biased the system toward safety and explainability over aggressive auto-resolution.

 - Another practical adjustment was introducing a fuzzy-match margin check in addition to a raw similarity threshold. During implementation, I found that high fuzzy scores alone were insufficient because multiple payer variants could score similarly. The margin check reduced incorrect automatic matches and routed borderline cases to the LLM instead.

 - Finally, I treated the “confidence threshold” requirement as two separate concepts: a normalization-stage confidence threshold for fuzzy matching acceptance, and a downstream business-rule threshold for triggering re-check review. Separating those concerns made the pipeline behavior easier to reason about and debug.

 - only csv download enabled for now, will need to implement excel later.

 - If we cannot map `insurance_on_file` to any payer, we mark **Unknown** (fix intake first) instead of also flagging “no history” as Re-check. That matches the spec line that Unknown should mean unmappable insurance;




## what i'd do differently

 - excel capabilities
 - parallelize the openapi calls(sequential right now)
 - repeated runs may re-call OpenAI for the same unseen strings - so use cache like Redis/local
 - add one more workflow to correct the payer i.e editable streamlit tabels with audit trails, etc.
 - csvs are reloaded ecery run, could implement db - postgres, etc.
 - get the plan type and tier and all the niche stuff from the insurance_on_file column if provided
 - a more refined ui with better filtering capabilities
