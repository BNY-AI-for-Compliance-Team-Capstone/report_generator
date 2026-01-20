"""
Main Streamlit application for SAR Report Generator.
Implements the full workflow: upload, generate, evaluate, select, and download.
"""

import streamlit as st
import json
import os
import sys
from pathlib import Path

# Add parent directory to path to allow imports
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))

# Import modules
from app.ingestion.parser import parse_sar_json, extract_case_info
from app.narrative_icl.generator import generate_narrative_icl, init_gemini_model
from app.narrative_nlg.generator import generate_narrative_nlg
from app.evaluation.metrics import evaluate_narrative
from app.selector.selector import select_best_narrative


# Page configuration
st.set_page_config(
    page_title="SAR Report Generator",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for better styling
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    /* Narrative boxes - white text on dark background */
    .narrative-box {
        background-color: #1e1e1e !important;
        padding: 1.5rem !important;
        border-radius: 0.5rem !important;
        border: 2px solid #404040 !important;
        max-height: 600px;
        overflow-y: auto;
        color: #ffffff !important;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif !important;
        font-size: 14px !important;
        line-height: 1.6 !important;
    }
    
    /* Force white text color ONLY inside narrative boxes */
    .narrative-box,
    .narrative-box * {
        color: #ffffff !important;
    }
    
    /* Ensure proper text rendering in narrative boxes */
    div[data-testid="stMarkdownContainer"] .narrative-box,
    div[data-testid="stMarkdownContainer"] .narrative-box * {
        color: #ffffff !important;
        background-color: transparent !important;
    }
    
    /* Improve overall page readability without breaking Streamlit theme */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    
    /* Better spacing for sections */
    h1, h2, h3 {
        margin-top: 1.5rem;
        margin-bottom: 1rem;
    }
    
    /* Improve text area readability */
    .stTextArea textarea {
        font-family: 'Courier New', monospace;
        font-size: 13px;
    }
    </style>
""",
    unsafe_allow_html=True,
)
def render_sar_page():
    """Render the original SAR narrative generator page (behavior unchanged)."""
    st.markdown(
        '<div class="main-header">SAR Report(Narrative) Generator</div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    # Main content area
    st.header("📤 Input SAR JSON Data")

    # Input method selection
    input_method = st.radio(
        "Choose input method:",
        [" Upload JSON File", "📝 Paste JSON Text"],
        horizontal=True,
        help="Select how you want to provide the SAR JSON data",
    )

    file_content = None
    input_source = None

    if input_method == "📁 Upload JSON File":
        uploaded_file = st.file_uploader(
            "Choose a SAR JSON file",
            type=["json"],
            help="Upload a synthetic SAR JSON file following the SAR Part II schema",
        )

        if uploaded_file is not None:
            file_content = uploaded_file.read().decode("utf-8")
            input_source = f"File: {uploaded_file.name}"

    else:  # Paste JSON Text
        st.markdown("**Paste your SAR JSON data below:**")

        # Pre-fill with example if available
        default_value = ""
        if "example_json" in st.session_state:
            default_value = st.session_state["example_json"]

        pasted_json = st.text_area(
            "JSON Content",
            value=default_value,
            height=300,
            help="Paste the complete SAR JSON data here. It can be a single object or an array of objects.",
            placeholder='{\n  "case_id": "...",\n  "SuspiciousActivityInformation": {...},\n  "activities": [...]\n}',
            key="json_text_area",
        )

        if pasted_json.strip():
            file_content = pasted_json.strip()
            input_source = "Pasted text"

    if file_content:
        # Parse and validate
        with st.spinner("Parsing and validating JSON data..."):
            sar_data, error = parse_sar_json(file_content)

        if error:
            st.error(f"❌ Error parsing JSON: {error}")
            st.info(
                "💡 **Tips:**\n- Ensure the JSON is valid (check for syntax errors)\n- Verify all required fields are present\n- Check that brackets and quotes are properly closed"
            )
            return

        st.success(f"✅ JSON data parsed successfully! (Source: {input_source})")

        # Extract case information
        case_info = extract_case_info(sar_data)

        # Display case summary
        with st.expander("Case Summary", expanded=False):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Case ID", case_info.get("case_id", "N/A"))
                st.metric("Amount", f"${case_info.get('amount', 0):,.2f}")
            with col2:
                st.metric("Date From", case_info.get("date_from", "N/A"))
                st.metric("Date To", case_info.get("date_to", "N/A"))
            with col3:
                st.metric("Activities", len(case_info.get("activities", [])))
                total_txs = sum(
                    len(act.get("transactions", []))
                    for act in case_info.get("activities", [])
                )
                st.metric("Total Transactions", total_txs)

        # Generate narratives
        if st.button(
            "🚀 Generate Narratives", type="primary", use_container_width=True
        ):
            with st.spinner("Generating narratives using both approaches..."):
                # Generate ICL narrative
                try:
                    model = init_gemini_model()
                    narrative_icl = generate_narrative_icl(case_info, model)
                except Exception as e:
                    st.error(f"Error generating ICL narrative: {str(e)}")
                    narrative_icl = (
                        "Error: Could not generate ICL narrative. Please check API key."
                    )

                # Generate NLG narrative
                narrative_nlg = generate_narrative_nlg(case_info)

            # Store in session state
            st.session_state["narrative_icl"] = narrative_icl
            st.session_state["narrative_nlg"] = narrative_nlg
            st.session_state["case_info"] = case_info

        # Display results if narratives are generated
        if "narrative_icl" in st.session_state and "narrative_nlg" in st.session_state:
            st.markdown("---")
            st.header("📝 Generated Narratives")

            # Evaluate both narratives
            with st.spinner("Evaluating narratives..."):
                metrics_icl = evaluate_narrative(
                    st.session_state["narrative_icl"], st.session_state["case_info"]
                )
                metrics_nlg = evaluate_narrative(
                    st.session_state["narrative_nlg"], st.session_state["case_info"]
                )

            # Select best narrative
            best_narrative, approach_name, best_metrics = select_best_narrative(
                st.session_state["narrative_icl"],
                st.session_state["narrative_nlg"],
                metrics_icl,
                metrics_nlg,
            )

            # Display side-by-side narratives
            col1, col2 = st.columns(2)

            with col1:
                st.subheader("Approach A: Few-Shot ICL")
                # Convert newlines to HTML breaks and ensure text color
                narrative_icl_html = st.session_state["narrative_icl"].replace(
                    chr(10), "<br>"
                )
                st.markdown(
                    f'<div class="narrative-box" style="color: #ffffff !important; background-color: #1e1e1e !important;">{narrative_icl_html}</div>',
                    unsafe_allow_html=True,
                )

                # ICL Metrics
                with st.expander("📈 ICL Evaluation Metrics"):
                    st.metric("Overall Score", f"{metrics_icl['overall_score']:.3f}")
                    st.metric("Completeness", f"{metrics_icl['completeness']:.3f}")
                    st.metric(
                        "Regulatory Alignment",
                        f"{metrics_icl['regulatory_alignment']:.3f}",
                    )
                    st.metric(
                        "Accuracy & Fidelity", f"{metrics_icl['accuracy_fidelity']:.3f}"
                    )
                    st.metric("Readability", f"{metrics_icl['readability']:.3f}")
                    st.metric(
                        "Clarity & Coherence", f"{metrics_icl['clarity_coherence']:.3f}"
                    )

            with col2:
                st.subheader("Approach B: Template-Based NLG")
                # Convert newlines to HTML breaks and ensure text color
                narrative_nlg_html = st.session_state["narrative_nlg"].replace(
                    chr(10), "<br>"
                )
                st.markdown(
                    f'<div class="narrative-box" style="color: #ffffff !important; background-color: #1e1e1e !important;">{narrative_nlg_html}</div>',
                    unsafe_allow_html=True,
                )

                # NLG Metrics
                with st.expander("📈 NLG Evaluation Metrics"):
                    st.metric("Overall Score", f"{metrics_nlg['overall_score']:.3f}")
                    st.metric("Completeness", f"{metrics_nlg['completeness']:.3f}")
                    st.metric(
                        "Regulatory Alignment",
                        f"{metrics_nlg['regulatory_alignment']:.3f}",
                    )
                    st.metric(
                        "Accuracy & Fidelity", f"{metrics_nlg['accuracy_fidelity']:.3f}"
                    )
                    st.metric("Readability", f"{metrics_nlg['readability']:.3f}")
                    st.metric(
                        "Clarity & Coherence", f"{metrics_nlg['clarity_coherence']:.3f}"
                    )

            # Evaluation metrics comparison table
            st.markdown("---")
            st.header("Evaluation Metrics Comparison")

            comparison_data = {
                "Metric": [
                    "Overall Score",
                    "Completeness (5 Ws + How)",
                    "Regulatory Alignment",
                    "Accuracy & Fidelity",
                    "Readability",
                    "Clarity & Coherence",
                ],
                "Few-Shot ICL": [
                    f"{metrics_icl['overall_score']:.3f}",
                    f"{metrics_icl['completeness']:.3f}",
                    f"{metrics_icl['regulatory_alignment']:.3f}",
                    f"{metrics_icl['accuracy_fidelity']:.3f}",
                    f"{metrics_icl['readability']:.3f}",
                    f"{metrics_icl['clarity_coherence']:.3f}",
                ],
                "Template-Based NLG": [
                    f"{metrics_nlg['overall_score']:.3f}",
                    f"{metrics_nlg['completeness']:.3f}",
                    f"{metrics_nlg['regulatory_alignment']:.3f}",
                    f"{metrics_nlg['accuracy_fidelity']:.3f}",
                    f"{metrics_nlg['readability']:.3f}",
                    f"{metrics_nlg['clarity_coherence']:.3f}",
                ],
            }

            st.dataframe(comparison_data, use_container_width=True, hide_index=True)

            # Best narrative selection
            st.markdown("---")
            st.header("🏆 Selected Narrative")

            st.success(
                f"**Selected Approach:** {approach_name} (Score: {best_metrics['overall_score']:.3f})"
            )

            st.markdown("### Final Narrative")
            st.markdown("*You can edit the narrative below before downloading.*")

            # Initialize edited narrative in session state if not exists
            if "edited_narrative" not in st.session_state:
                st.session_state["edited_narrative"] = best_narrative

            # Update edited narrative if best narrative changed (new narrative generated)
            if st.session_state.get("last_best_narrative") != best_narrative:
                st.session_state["edited_narrative"] = best_narrative
                st.session_state["last_best_narrative"] = best_narrative

            # Reset button to restore original (placed before text_area so it processes first)
            reset_col1, reset_col2 = st.columns([1, 4])
            with reset_col1:
                if st.button(
                    "🔄 Reset to Original",
                    help="Restore the original generated narrative",
                    key="reset_narrative_button",
                ):
                    st.session_state["edited_narrative"] = best_narrative
                    st.session_state["last_best_narrative"] = best_narrative
                    st.rerun()
            with reset_col2:
                st.write("")  # Spacer

            # Editable text area for the final narrative
            edited_narrative = st.text_area(
                "Edit Narrative (Click to edit, then copy/paste as needed):",
                value=st.session_state["edited_narrative"],
                height=400,
                help="Edit the narrative text here. You can copy and paste it after editing.",
                key="final_narrative_editor",
            )

            # Update session state with edited version
            st.session_state["edited_narrative"] = edited_narrative

            # Show word/character count
            word_count = len(edited_narrative.split())
            char_count = len(edited_narrative)
            col1, col2 = st.columns(2)
            with col1:
                st.caption(f"📝 Word count: {word_count}")
            with col2:
                st.caption(f"📊 Character count: {char_count}")

            # Download button
            st.markdown("---")
            st.header("💾 Download")

            # Use edited narrative if available, otherwise use original
            final_narrative_for_download = st.session_state.get(
                "edited_narrative", best_narrative
            )

            # Create download data
            download_data = {
                "case_id": st.session_state["case_info"].get("case_id", "unknown"),
                "selected_approach": approach_name,
                "evaluation_metrics": best_metrics,
                "narrative": final_narrative_for_download,
                "original_narrative": best_narrative,
                "was_edited": final_narrative_for_download != best_narrative,
                "generated_date": str(
                    Path(__file__).stat().st_mtime
                ),  # Simple timestamp
            }

            json_str = json.dumps(download_data, indent=2)

            st.download_button(
                label="📥 Download Final Narrative (JSON)",
                data=json_str,
                file_name=f"sar_narrative_{case_info.get('case_id', 'unknown')}.json",
                mime="application/json",
                help="Downloads the narrative with metadata (includes edited version if modified)",
            )

            # Also provide plain text download (uses edited version)
            st.download_button(
                label="📄 Download Final Narrative (TXT)",
                data=final_narrative_for_download,
                file_name=f"sar_narrative_{case_info.get('case_id', 'unknown')}.txt",
                mime="text/plain",
                help="Downloads the narrative as plain text (includes your edits if modified)",
            )

            # Show indicator if narrative was edited
            if final_narrative_for_download != best_narrative:
                st.info(
                    "ℹ️ The narrative has been edited. Downloads will include your changes."
                )
    else:
        # Show example or instructions
        st.info(
            "👆 Please provide SAR JSON data to begin. You can either upload a file or paste JSON text."
        )

        # Show example structure
        with st.expander("📖 Expected JSON Structure"):
            st.markdown(
                """
            The JSON can be either:
            - **Single object**: A single SAR case
            - **Array of objects**: Multiple cases (first case will be used)
            """
            )
            st.code(
                """
{
  "case_id": "uuid",
  "SuspiciousActivityInformation": {
    "26_AmountInvolved": {
      "amount_usd": 123456.78,
      "no_amount": false
    },
    "27_DateOrDateRange": {
      "from": "01/15/2024",
      "to": "02/29/2024"
    },
    "29_Structuring": ["Multiple transactions below CTR threshold"],
    "31_Fraud": ["Wire"],
    "33_MoneyLaundering": ["Suspicious EFT/wire transfers"],
    "39_ProductTypesInvolved": ["Residential mortgage"],
    "40_InstrumentTypesInvolved": ["Funds transfer"]
  },
  "activities": [
    {
      "activity_id": "uuid",
      "categories": {
        "29_Structuring": ["Multiple transactions below CTR threshold"]
      },
      "transactions": [
        {
          "tx_id": "uuid",
          "timestamp": "01/20/2024 10:15:00",
          "amount_usd": 9500.0,
          "product_type": "Residential mortgage",
          "instrument_type": "Funds transfer",
          "notes": "Wire transfer below $10k threshold"
        }
      ]
    }
    ]
  }
            """,
                language="json",
            )

        # Quick example button for pasting
        if input_method == "📝 Paste JSON Text":
            st.markdown("---")
            st.subheader("💡 Quick Start")

            # Try to load example from file if it exists
            example_file_path = (
                Path(__file__).parent.parent / "sar_partII_valid_20case.json"
            )
            if example_file_path.exists():
                col1, col2 = st.columns([3, 1])
                with col1:
                    if st.button(
                        "📋 Load Example JSON (First Case)",
                        help="Loads the first case from the example file",
                        use_container_width=True,
                    ):
                        try:
                            with open(example_file_path, "r") as f:
                                example_data = json.load(f)
                                if (
                                    isinstance(example_data, list)
                                    and len(example_data) > 0
                                ):
                                    example_json = json.dumps(example_data[0], indent=2)
                                    st.session_state["example_json"] = example_json
                                    st.rerun()
                        except Exception as e:
                            st.error(f"Error loading example: {str(e)}")
                with col2:
                    if "example_json" in st.session_state:
                        if st.button("🗑️ Clear", use_container_width=True):
                            del st.session_state["example_json"]
                            st.rerun()

            # Show example JSON if loaded
            if "example_json" in st.session_state:
                st.info(
                    "💡 Example JSON loaded below. You can edit it before using it."
                )
                # Note: The example will appear in the text_area above via session state


def main():
    """Main application function with simple navigation shell."""
    # Sidebar for configuration and navigation
    with st.sidebar:
        st.header("⚙️ Configuration")
        st.markdown("### API Setup")

        # Check for Gemini API key
        gemini_key = os.getenv("GEMINI_API_KEY")
        if not gemini_key:
            st.warning("⚠️ GEMINI_API_KEY not set in environment")
            st.info("Set it using: `export GEMINI_API_KEY='your-key'`")
            gemini_key_input = st.text_input("Or enter API key here:", type="password")
            if gemini_key_input:
                os.environ["GEMINI_API_KEY"] = gemini_key_input
                gemini_key = gemini_key_input

        st.markdown("---")
        st.markdown("### Workspace")
        page = st.radio(
            "Select workspace",
            (
                "SAR Narrative Generator",
                "CTR – New Filing",
                "CTR – Filed Reports",
            ),
            key="nav_page",
        )

        st.markdown("---")
        st.markdown("### About")
        st.info(
            """
        This application generates SAR narratives using two approaches:
        1. **Few-Shot ICL**: Uses in-context learning with examples
        2. **Template-Based NLG**: Uses predefined templates
        
        Both narratives are evaluated and the best one is selected.
        """
        )

    if page == "SAR Narrative Generator":
        render_sar_page()
    elif page == "CTR – New Filing":
        from app.ctr.ctr_ui import render_ctr_new_filing_page

        render_ctr_new_filing_page()
    else:
        from app.ctr.ctr_ui import render_ctr_filed_reports_page

        render_ctr_filed_reports_page()


if __name__ == "__main__":
    main()
