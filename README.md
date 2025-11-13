# SAR Report Generator & Copilot

AI-powered Compliance Report Narrative generator that transforms structured suspicious-activity data into regulator-ready Suspicious Activity Reports (SARs).

## Features

- **Dual Narrative Generation Approaches:**
  - **Approach A**: Few-Shot In-Context Learning (ICL) using Gemini AI
  - **Approach B**: Template-Based Natural Language Generation (NLG)

- **Comprehensive Evaluation:**
  - Accuracy & Fidelity to JSON fields
  - Completeness (5 Ws + How)
  - Regulatory alignment with FinCEN structure
  - Clarity & coherence
  - Readability/linguistic quality

- **Interactive Web Interface:**
  - Upload SAR JSON files
  - Side-by-side narrative comparison
  - Evaluation metrics dashboard
  - Automatic best narrative selection
  - Download functionality

## Installation

1. **Clone the repository** (if not already done):
   ```bash
   cd "/Users/Shared/Transferred/Duke/Capstone Project/report_generator"
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up Gemini API Key:**
   ```bash
   export GEMINI_API_KEY='your-api-key-here'
   ```
   
   Or you can enter it in the Streamlit app sidebar.

## Running the Application

1. **Navigate to the project directory:**
   ```bash
   cd "/Users/Shared/Transferred/Duke/Capstone Project/report_generator"
   ```

2. **Start the Streamlit app:**
   ```bash
   streamlit run app/app.py
   ```
   
   Or use the run script:
   ```bash
   ./run_app.sh
   ```

3. **Access the application:**
   - Open your browser to `http://localhost:8501`
   - The app will automatically open in your default browser
   
**Important:** Make sure you run the command from the project root directory (where `app/` folder is located).

## Usage

1. **Upload a SAR JSON file:**
   - Click "Choose a SAR JSON file"
   - Select a JSON file following the SAR Part II schema
   - Example file: `sar_partII_valid_20case.json`

2. **Generate Narratives:**
   - Click the "🚀 Generate Narratives" button
   - The system will generate narratives using both approaches

3. **Review Results:**
   - View both narratives side-by-side
   - Check evaluation metrics for each approach
   - Review the comparison table

4. **Download:**
   - The best narrative is automatically selected
   - Download as JSON or TXT format

## Project Structure

```
report_generator/
├── app/
│   ├── __init__.py
│   ├── app.py                 # Main Streamlit application
│   ├── ingestion/
│   │   ├── __init__.py
│   │   └── parser.py          # JSON parsing and validation
│   ├── narrative_icl/
│   │   ├── __init__.py
│   │   └── generator.py       # Few-shot ICL narrative generation
│   ├── narrative_nlg/
│   │   ├── __init__.py
│   │   └── generator.py       # Template-based NLG generation
│   ├── evaluation/
│   │   ├── __init__.py
│   │   └── metrics.py         # Evaluation metrics
│   └── selector/
│       ├── __init__.py
│       └── selector.py         # Best narrative selection
├── requirements.txt
├── sar_partII_valid_20case.json  # Example SAR data
└── README.md
```

## Evaluation Metrics

The system evaluates narratives based on:

1. **Completeness**: Checks for 5 Ws + How (Who, What, When, Where, Why, How)
2. **Regulatory Alignment**: Verifies FinCEN structure (Introduction, Body, Conclusion)
3. **Accuracy & Fidelity**: Ensures narrative matches JSON data fields
4. **Readability**: Assesses sentence structure and linguistic quality
5. **Clarity & Coherence**: Evaluates logical flow and transitions

## Requirements

- Python 3.8+
- Streamlit 1.28.0+
- Google Generative AI SDK
- Valid Gemini API key

## Notes

- The ICL approach requires a valid Gemini API key
- The NLG approach works offline without API calls
- Both approaches are evaluated and the best one is automatically selected
- The application runs entirely locally

## License

See LICENSE file for details.
