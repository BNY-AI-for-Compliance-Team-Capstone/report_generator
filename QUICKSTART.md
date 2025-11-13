# Quick Start Guide

## Prerequisites

1. Python 3.8 or higher
2. Gemini API Key (for ICL approach - optional, NLG works without it)

## Setup (One-Time)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set Gemini API Key (optional but recommended):**
   ```bash
   export GEMINI_API_KEY='your-api-key-here'
   ```
   
   Or enter it in the app sidebar when running.

## Running the Application

**Important:** Always run from the project root directory (where the `app/` folder is located).

### Option 1: Using Streamlit directly
```bash
cd "/Users/Shared/Transferred/Duke/Capstone Project/report_generator"
streamlit run app/app.py
```

### Option 2: Using the run script
```bash
cd "/Users/Shared/Transferred/Duke/Capstone Project/report_generator"
./run_app.sh
```

### Option 3: Using Python module syntax
```bash
cd "/Users/Shared/Transferred/Duke/Capstone Project/report_generator"
python -m streamlit run app/app.py
```

The application will automatically open in your browser at `http://localhost:8501`

## Using the Application

1. **Upload a SAR JSON file:**
   - Use the example file: `sar_partII_valid_20case.json`
   - Or create your own following the SAR Part II schema

2. **Click "Generate Narratives"** to create narratives using both approaches

3. **Review the results:**
   - Compare both narratives side-by-side
   - Check evaluation metrics
   - See which approach scored higher

4. **Download the best narrative:**
   - The system automatically selects the best narrative
   - Download as JSON or TXT format

## Troubleshooting

**Issue: "GEMINI_API_KEY not set"**
- Solution: Set the environment variable or enter it in the sidebar
- Note: NLG approach works without API key

**Issue: "Error parsing file"**
- Solution: Ensure your JSON follows the SAR Part II schema
- Check that required fields are present

**Issue: "Error generating ICL narrative"**
- Solution: Verify your Gemini API key is valid
- Check your internet connection
- NLG approach will still work

## Example Workflow

1. Start the app: `streamlit run app/app.py`
2. Upload `sar_partII_valid_20case.json`
3. Click "Generate Narratives"
4. Review both narratives and metrics
5. Download the selected best narrative

That's it! The system handles everything automatically.

