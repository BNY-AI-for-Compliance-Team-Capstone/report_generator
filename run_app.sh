#!/bin/bash
# Simple script to run the SAR Report Generator Streamlit app

echo "Starting SAR Report Generator..."
echo "Make sure you have set GEMINI_API_KEY environment variable"
echo ""

# Get the directory where the script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if GEMINI_API_KEY is set
if [ -z "$GEMINI_API_KEY" ]; then
    echo "Warning: GEMINI_API_KEY not set. ICL approach will not work."
    echo "Set it with: export GEMINI_API_KEY='your-key'"
    echo ""
fi

# Run Streamlit from the project root directory
streamlit run app/app.py

