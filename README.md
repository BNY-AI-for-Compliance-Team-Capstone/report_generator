# SAR Report Generator

This project turns structured suspicious-activity data into regulator-ready Suspicious Activity Reports (SARs). Compliance analysts upload a FinCEN Part II JSON file, the system generates two narrative options (one created with Gemini-based in-context learning, one created with a deterministic template engine), evaluates each draft, and recommends the version that best satisfies investigative and regulatory standards. The workflow shortens narrative drafting time from hours to minutes while keeping humans firmly in the review loop.

## What This Repository Provides

- **Narrative generation engines** – `app/narrative_icl` drives the Gemini few-shot prompt, while `app/narrative_nlg` assembles a facts-first template that works completely offline.
- **Evaluator and selector** – `app/evaluation/metrics.py` scores each narrative for completeness, accuracy, clarity, readability, and FinCEN alignment. `app/selector/selector.py` uses those scores to pick the best candidate.
- **Streamlit UI** – `app/app.py` exposes an analyst-friendly interface with file upload, narrative preview panes, scoring dashboards, and download buttons.
- **Reference data** – Sample SAR JSONs, FinCEN field mappings, and narrative examples make it easy to test the system end to end.

## Architecture at a Glance

```
JSON ingestion ──► data validation ──► dual narrative generators
                                      │
                                      └─► evaluation metrics ──► selector ──► analyst review/download
```

Each generator reads the same normalized JSON. The evaluator computes rule-based metrics that emphasize the 5 Ws + How and FinCEN structure. Results are surfaced in Streamlit so analysts can inspect every sentence before submitting to regulators.

## Getting Started

1. **Clone and enter the repo**
   ```bash
   git clone <repo-url>
   cd report_generator
   ```
2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```
3. **Provide a Gemini API key (for the ICL path)**
   ```bash
   export GEMINI_API_KEY='your-api-key-here'
   ```
   You can also paste the key directly into the Streamlit sidebar. The template-based generator works without any external services.

## Run the Streamlit Copilot

```bash
streamlit run app/app.py
# or use the helper script
./run_app.sh
```

The interface launches at `http://localhost:8501`. Keep the terminal in the project root so the app can locate its data files.

## Analyst Workflow

1. **Upload data** – Click “Choose a SAR JSON file” and select a document that follows the Part II schema (examples live in `sar_dataset.json` and `sar_data_prev.json`).
2. **Generate** – Press “🚀 Generate Narratives” to run both engines. Progress indicators surface inside the app.
3. **Compare** – Review the side-by-side narratives, evaluation radar, and metric tables to understand why one version scores higher.
4. **Download & share** – The selector highlights the top-scoring narrative and enables TXT/JSON downloads for case management systems.

## Project Structure

```
report_generator/
├── app/
│   ├── app.py              # Streamlit UX entry point
│   ├── ingestion/parser.py # Validates & normalizes SAR JSON
│   ├── narrative_icl/      # Gemini few-shot prompting
│   ├── narrative_nlg/      # Offline template writer
│   ├── evaluation/metrics.py
│   └── selector/selector.py
├── data/                   # Optional local storage
├── sar_dataset.json        # Sample SAR payloads
├── fincen_sar_fields.json  # Field definitions & hints
└── README.md
```

## Evaluation Criteria

The evaluator scores every narrative on:

1. **Completeness** – Explicit coverage of the 5 Ws + How.
2. **Regulatory alignment** – Introduction, body, and conclusion structure mirrors FinCEN guidance.
3. **Accuracy & fidelity** – Narrative facts must match their originating JSON fields.
4. **Readability** – Sentence length, transitions, and tone stay professional and concise.
5. **Clarity & coherence** – Events unfold logically so analysts can trace activity quickly.

## Requirements

- Python 3.8+
- Streamlit 1.28+
- Google Generative AI SDK (for the ICL path)
- Valid Gemini API key (or skip to rely solely on the template generator)

## Notes

- The entire workflow runs locally; only the Gemini call leaves your machine.
- Either generator can be used independently. The selector simply surfaces the stronger option for the analyst.
- The repo doubles as an experimentation harness: you can plug in new prompts, templates, or scoring rules without touching the UI shell.

## License

See `LICENSE` for full terms.
