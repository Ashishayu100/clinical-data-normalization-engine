"""Streamlit frontend for the Clinical Data Normalization Engine."""

import streamlit as st
import json
import time
import uuid
import pandas as pd
from datetime import datetime
from pathlib import Path

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

from app.ingestion.pdf_parser import PDFParser
from app.ingestion.document_classifier import DocumentClassifier
from app.extraction.clinical_extractor import ClinicalExtractor
from app.extraction.financial_extractor import FinancialExtractor
from app.extraction.nlp_pipeline import NLPPipeline
from app.fhir.mapper import FHIRMapper
from app.fhir.validator import FHIRValidator
from app.reconciliation.revenue_analyzer import RevenueAnalyzer
from app.models.schemas import ExtractionResult

# ─── Page Config ────────────────────────────────────────────────────
st.set_page_config(
    page_title="Clinical Data Normalization Engine",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS for professional look ───────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #065A82 0%, #028090 50%, #00A896 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
    }
    .main-header h1 { color: white; font-size: 1.8rem; margin: 0; }
    .main-header p { color: #B2DFDB; margin: 0.3rem 0 0 0; font-size: 0.95rem; }
    .metric-card {
        background: #f8fffe;
        border: 1px solid #e0f2f1;
        border-radius: 10px;
        padding: 1rem;
        text-align: center;
        border-left: 4px solid #028090;
    }
    .metric-card h3 { color: #065A82; font-size: 2rem; margin: 0; }
    .metric-card p { color: #64748b; font-size: 0.85rem; margin: 0.2rem 0 0 0; }
    .severity-critical { color: #e74c3c; font-weight: bold; }
    .severity-high { color: #f39c12; font-weight: bold; }
    .severity-medium { color: #f1c40f; font-weight: bold; }
    .severity-low { color: #27ae60; font-weight: bold; }
    div[data-testid="stMetric"] {
        background-color: #f8fffe;
        border: 1px solid #e0f2f1;
        border-radius: 8px;
        padding: 12px 16px;
        border-left: 3px solid #028090;
    }
    .stTabs [data-baseweb="tab-list"] { gap: 4px; }
    .stTabs [data-baseweb="tab"] {
        background-color: #f0f7f4;
        border-radius: 6px 6px 0 0;
        padding: 8px 20px;
    }
    .stTabs [aria-selected="true"] {
        background-color: #028090 !important;
        color: white !important;
    }
</style>
""", unsafe_allow_html=True)

# ─── Components ─────────────────────────────────────────────────────
@st.cache_resource
def load_components():
    nlp = NLPPipeline()
    return {
        "pdf_parser": PDFParser(),
        "classifier": DocumentClassifier(),
        "clinical_extractor": ClinicalExtractor(nlp),
        "financial_extractor": FinancialExtractor(),
        "fhir_mapper": FHIRMapper(),
        "fhir_validator": FHIRValidator(),
        "revenue_analyzer": RevenueAnalyzer(),
    }

components = load_components()

# ─── Load demo samples ──────────────────────────────────────────────
DEMO_DIR = Path(__file__).parent / "demo" / "samples"
DEMO_SAMPLES = {}
if DEMO_DIR.exists():
    for f in sorted(DEMO_DIR.glob("*.txt")):
        DEMO_SAMPLES[f.stem.replace("_", " ").title()] = f.read_text(encoding="utf-8")

if not DEMO_SAMPLES:
    DEMO_SAMPLES["Discharge Summary"] = """DISCHARGE SUMMARY\n\nHospital Name: City General Hospital\nPatient Name: Rajesh Kumar\nPatient ID: MRN-2024-7845\nAge: 58 years    Gender: Male\nDate of Admission: 15/01/2024\nDate of Discharge: 22/01/2024\nAttending Physician: Dr. Priya Sharma\n\nCHIEF COMPLAINT:\nChest pain and shortness of breath for 2 days\n\nDIAGNOSIS:\n1. I21.9 - Acute Myocardial Infarction, unspecified\n2. I10 - Essential Hypertension\n3. E11.9 - Type 2 Diabetes Mellitus without complications\n4. E78.5 - Dyslipidemia\n\nPROCEDURES:\n1. Coronary angiography performed on 16/01/2024\n2. Percutaneous coronary intervention (PCI) with stent placement on 17/01/2024\n3. Echocardiography on 18/01/2024\n\nMEDICATIONS:\n1. Aspirin 150 mg once daily\n2. Clopidogrel 75 mg once daily\n3. Atorvastatin 40 mg once daily\n4. Metoprolol 50 mg twice daily\n5. Metformin 500 mg twice daily\n6. Ramipril 5 mg once daily\n\nLAB RESULTS:\nHemoglobin: 13.2 g/dl\nWBC: 11500 /cumm\nCreatinine: 1.1 mg/dl\nBlood Glucose: 186 mg/dl\nSGOT: 42 U/L\nSGPT: 38 U/L\nTroponin I: 4.8 ng/ml\nSodium: 138 meq/l\nPotassium: 4.2 meq/l\n\nBILLING SUMMARY:\nClaim Number: CLM-2024-98765\nRoom Charges (7 days)                  5,000.00    35,000.00\nCoronary Angiography                              45,000.00\nPCI with Stent Placement                         185,000.00\nEchocardiography                                   8,000.00\nICU/CCU Charges (2 days)              15,000.00    30,000.00\nLaboratory Investigations                          12,500.00\nMedications                                        18,200.00\nNursing Charges                                     7,500.00\nConsultation Charges                                5,000.00\n\nTotal Charges: Rs. 346,200.00\nInsurance Covered: Rs. 280,000.00\nPatient Responsibility: Rs. 66,200.00\nBill Date: 22/01/2024"""

# ─── Sidebar ────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🏥 Normalization Engine")
    st.caption("PS-2 | AI-Powered Clinical Data Normalization")
    st.divider()

    mode = st.radio("Input Mode", ["📄 Upload Document", "📁 Batch Upload", "📝 Paste Text", "🧪 Demo Samples"], index=3)

    st.divider()
    st.markdown("#### Pipeline Modules")
    st.markdown("""
    `M1` Data Ingestion (PDF/OCR)
    `M2` AI Extraction (NLP)
    `M3` FHIR R4 Mapping
    `M4` Revenue Reconciliation
    """)

    st.divider()
    st.markdown("#### Tech Stack")
    st.code("FastAPI + Streamlit + spaCy\npdfplumber + FHIR R4 + SQLite\nrapidfuzz + Pydantic v2", language=None)

# ─── Header ─────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🏥 AI-Powered Clinical & Administrative Data Normalization Engine</h1>
    <p>Ingest medical documents → Extract clinical & financial data → Map to FHIR R4 → Reconcile revenue</p>
</div>
""", unsafe_allow_html=True)

# ─── Helper: Build Plotly charts ────────────────────────────────────
def build_charts(clinical, financial, reconciliation, fhir_result):
    """Build all Plotly visualizations."""
    charts = {}
    if not HAS_PLOTLY:
        return charts

    COLORS = ["#065A82", "#028090", "#00A896", "#02C39A", "#F39C12", "#E74C3C", "#8E44AD", "#2ECC71"]

    # 1. Extraction summary bar chart
    ext_data = {
        "Category": ["Diagnoses", "Procedures", "Medications", "Lab Results"],
        "Count": [len(clinical.diagnoses), len(clinical.procedures), len(clinical.medications), len(clinical.lab_results)],
    }
    fig_ext = px.bar(ext_data, x="Category", y="Count", color="Category",
                     color_discrete_sequence=COLORS[:4], title="Extracted Data Summary")
    fig_ext.update_layout(showlegend=False, height=350, plot_bgcolor="rgba(0,0,0,0)")
    charts["extraction_bar"] = fig_ext

    # 2. Code coverage donut
    coded = sum(1 for d in clinical.diagnoses if d.icd10_code)
    uncoded = len(clinical.diagnoses) - coded
    if coded + uncoded > 0:
        fig_donut = go.Figure(go.Pie(
            labels=["Coded (ICD-10)", "Uncoded"],
            values=[coded, uncoded],
            hole=0.6,
            marker_colors=["#028090", "#E0E0E0"],
        ))
        fig_donut.update_layout(title="Diagnosis Code Coverage", height=300,
                                annotations=[{"text": f"{coded}/{coded+uncoded}", "showarrow": False, "font_size": 24}])
        charts["code_coverage"] = fig_donut

    # 3. Discrepancy severity pie chart
    if reconciliation.discrepancies:
        sev_counts = {}
        for d in reconciliation.discrepancies:
            sev_counts[d.severity.upper()] = sev_counts.get(d.severity.upper(), 0) + 1
        sev_colors = {"CRITICAL": "#E74C3C", "HIGH": "#F39C12", "MEDIUM": "#F1C40F", "LOW": "#27AE60"}
        fig_sev = go.Figure(go.Pie(
            labels=list(sev_counts.keys()),
            values=list(sev_counts.values()),
            marker_colors=[sev_colors.get(s, "#999") for s in sev_counts.keys()],
            hole=0.5,
        ))
        fig_sev.update_layout(title="Discrepancy Severity Distribution", height=300)
        charts["severity_pie"] = fig_sev

    # 4. Financial breakdown
    fin = financial.financial
    if fin.total_charges and fin.insurance_covered:
        fig_fin = go.Figure(go.Bar(
            x=["Total Charges", "Insurance Covered", "Patient Share"],
            y=[fin.total_charges or 0, fin.insurance_covered or 0, fin.patient_responsibility or 0],
            marker_color=["#065A82", "#028090", "#F39C12"],
            text=[f"₹{v:,.0f}" for v in [fin.total_charges or 0, fin.insurance_covered or 0, fin.patient_responsibility or 0]],
            textposition="outside",
        ))
        fig_fin.update_layout(title="Financial Breakdown", height=350, plot_bgcolor="rgba(0,0,0,0)", yaxis_title="Amount (₹)")
        charts["financial_bar"] = fig_fin

    # 5. FHIR resource type distribution
    if fhir_result.bundle:
        rt_counts = {}
        for entry in fhir_result.bundle.get("entry", []):
            rt = entry["resource"].get("resourceType", "Unknown")
            rt_counts[rt] = rt_counts.get(rt, 0) + 1
        fig_fhir = px.bar(x=list(rt_counts.keys()), y=list(rt_counts.values()),
                          color=list(rt_counts.keys()), color_discrete_sequence=COLORS,
                          title="FHIR Resources Generated", labels={"x": "Resource Type", "y": "Count"})
        fig_fhir.update_layout(showlegend=False, height=350, plot_bgcolor="rgba(0,0,0,0)")
        charts["fhir_bar"] = fig_fhir

    # 6. Reconciliation gauge
    score = reconciliation.reconciliation_score
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title={"text": "Reconciliation Score"},
        gauge={
            "axis": {"range": [0, 100]},
            "bar": {"color": "#028090"},
            "steps": [
                {"range": [0, 40], "color": "#FFCDD2"},
                {"range": [40, 70], "color": "#FFF9C4"},
                {"range": [70, 100], "color": "#C8E6C9"},
            ],
            "threshold": {"line": {"color": "red", "width": 2}, "thickness": 0.75, "value": 80},
        },
    ))
    fig_gauge.update_layout(height=280)
    charts["gauge"] = fig_gauge

    # 7. Confidence scatter for diagnoses
    if clinical.diagnoses:
        diag_data = [{
            "Diagnosis": d.description[:40],
            "Confidence": d.confidence * 100,
            "Has Code": "Yes" if d.icd10_code else "No",
        } for d in clinical.diagnoses]
        df = pd.DataFrame(diag_data)
        fig_conf = px.scatter(df, x="Diagnosis", y="Confidence", color="Has Code",
                              color_discrete_map={"Yes": "#028090", "No": "#E74C3C"},
                              title="Diagnosis Extraction Confidence", size="Confidence", size_max=15)
        fig_conf.update_layout(height=350, plot_bgcolor="rgba(0,0,0,0)")
        charts["confidence_scatter"] = fig_conf

    return charts


# ─── Process single document ────────────────────────────────────────
def process_document(text, doc_id):
    """Run the full pipeline on text and return all results."""
    doc_type, confidence = components["classifier"].classify(text)
    classify_details = components["classifier"].classify_with_details(text)

    clinical = components["clinical_extractor"].extract(text)
    financial = components["financial_extractor"].extract(text)

    extraction = ExtractionResult(
        document_id=doc_id, document_type=doc_type,
        clinical=clinical, financial=financial,
        raw_text=text[:5000], extraction_timestamp=datetime.now().isoformat(),
    )

    fhir_result = components["fhir_mapper"].map(extraction)
    validation = components["fhir_validator"].validate_bundle(fhir_result.bundle)
    reconciliation = components["revenue_analyzer"].analyze(extraction)

    return {
        "doc_type": doc_type, "confidence": confidence, "classify_details": classify_details,
        "clinical": clinical, "financial": financial, "extraction": extraction,
        "fhir_result": fhir_result, "validation": validation, "reconciliation": reconciliation,
    }


# ─── Render results ─────────────────────────────────────────────────
def render_results(r, doc_id, elapsed):
    """Render all result tabs with charts."""
    clinical = r["clinical"]
    financial = r["financial"]
    fhir_result = r["fhir_result"]
    reconciliation = r["reconciliation"]
    validation = r["validation"]
    extraction = r["extraction"]

    charts = build_charts(clinical, financial, reconciliation, fhir_result)

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📊 Dashboard", "🔍 Extraction", "📈 Analytics",
        "🔗 FHIR Resources", "💰 Reconciliation", "⬇️ Export",
    ])

    # ── Tab 1: Dashboard ──
    with tab1:
        # Key metrics row
        m = st.columns(6)
        m[0].metric("Doc Type", r["doc_type"].value.replace("_", " ").title())
        m[1].metric("Diagnoses", len(clinical.diagnoses))
        m[2].metric("Procedures", len(clinical.procedures))
        m[3].metric("FHIR Resources", fhir_result.bundle["total"] if fhir_result.bundle else 0)
        m[4].metric("Recon Score", f"{reconciliation.reconciliation_score:.0f}/100")
        m[5].metric("Time", f"{elapsed:.1f}s")

        col1, col2 = st.columns(2)
        with col1:
            if "extraction_bar" in charts:
                st.plotly_chart(charts["extraction_bar"], use_container_width=True)
            if "financial_bar" in charts:
                st.plotly_chart(charts["financial_bar"], use_container_width=True)
        with col2:
            if "gauge" in charts:
                st.plotly_chart(charts["gauge"], use_container_width=True)
            if "code_coverage" in charts:
                st.plotly_chart(charts["code_coverage"], use_container_width=True)

    # ── Tab 2: Extraction Detail ──
    with tab2:
        st.subheader("Patient Information")
        patient = clinical.patient
        cols = st.columns(5)
        cols[0].metric("Name", patient.name or "N/A")
        cols[1].metric("ID", patient.patient_id or "N/A")
        cols[2].metric("Age", patient.age or "N/A")
        cols[3].metric("Gender", patient.gender or "N/A")
        cols[4].metric("Confidence", f"{r['confidence']:.0%}")

        cl, cr = st.columns(2)
        with cl:
            st.subheader(f"Diagnoses ({len(clinical.diagnoses)})")
            for d in clinical.diagnoses:
                icon = "🔴" if d.is_primary else "🔵"
                code = f" `{d.icd10_code}`" if d.icd10_code else " ⚠️"
                st.markdown(f"{icon} **{d.description}**{code} — {d.confidence:.0%}")

            st.subheader(f"Procedures ({len(clinical.procedures)})")
            for p in clinical.procedures:
                code = f" `{p.cpt_code}`" if p.cpt_code else " ⚠️"
                st.markdown(f"🔧 **{p.description}**{code}")

        with cr:
            st.subheader(f"Medications ({len(clinical.medications)})")
            for med in clinical.medications:
                dosage = f" — {med.dosage}" if med.dosage else ""
                freq = f" {med.frequency}" if med.frequency else ""
                st.markdown(f"💊 **{med.name}**{dosage}{freq}")

            st.subheader(f"Lab Results ({len(clinical.lab_results)})")
            if clinical.lab_results:
                lab_df = pd.DataFrame([{
                    "Test": lr.test_name, "Value": lr.value,
                    "Unit": lr.unit or "", "Flag": lr.flag or "",
                } for lr in clinical.lab_results])
                st.dataframe(lab_df, use_container_width=True, hide_index=True)

        # Financial
        fin = financial.financial
        if fin.total_charges:
            st.divider()
            st.subheader("Financial Summary")
            fc = st.columns(4)
            fc[0].metric("Total Charges", f"₹{fin.total_charges:,.0f}" if fin.total_charges else "N/A")
            fc[1].metric("Insurance", f"₹{fin.insurance_covered:,.0f}" if fin.insurance_covered else "N/A")
            fc[2].metric("Patient Due", f"₹{fin.patient_responsibility:,.0f}" if fin.patient_responsibility else "N/A")
            fc[3].metric("Claim #", fin.claim_number or "N/A")

            if fin.line_items:
                items_df = pd.DataFrame([{
                    "Description": li.description, "Code": li.code or "",
                    "Qty": li.quantity, "Amount": f"₹{li.total_price:,.0f}" if li.total_price else "",
                } for li in fin.line_items])
                st.dataframe(items_df, use_container_width=True, hide_index=True)

    # ── Tab 3: Analytics (Charts) ──
    with tab3:
        c1, c2 = st.columns(2)
        with c1:
            if "confidence_scatter" in charts:
                st.plotly_chart(charts["confidence_scatter"], use_container_width=True)
            if "severity_pie" in charts:
                st.plotly_chart(charts["severity_pie"], use_container_width=True)
        with c2:
            if "fhir_bar" in charts:
                st.plotly_chart(charts["fhir_bar"], use_container_width=True)
            if "financial_bar" in charts:
                st.plotly_chart(charts["financial_bar"], use_container_width=True)

        # Discrepancy type breakdown
        if reconciliation.discrepancies:
            type_counts = {}
            for d in reconciliation.discrepancies:
                t = d.discrepancy_type.value.replace("_", " ").title()
                type_counts[t] = type_counts.get(t, 0) + 1
            if HAS_PLOTLY:
                fig = px.bar(x=list(type_counts.keys()), y=list(type_counts.values()),
                             color=list(type_counts.keys()), title="Discrepancy Types Breakdown",
                             labels={"x": "Type", "y": "Count"})
                fig.update_layout(showlegend=False, height=350, plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)

    # ── Tab 4: FHIR Resources ──
    with tab4:
        vc1, vc2, vc3 = st.columns(3)
        vc1.metric("Total Resources", fhir_result.bundle["total"] if fhir_result.bundle else 0)
        vc2.metric("Validation", "✅ Valid" if validation.get("valid") else f"❌ {len(validation.get('errors', []))} errors")
        vc3.metric("Warnings", len(validation.get("warnings", [])))

        if fhir_result.bundle:
            rt_counts = {}
            for entry in fhir_result.bundle.get("entry", []):
                rt = entry["resource"].get("resourceType", "Unknown")
                rt_counts[rt] = rt_counts.get(rt, 0) + 1
            st.markdown("**Resources:** " + " | ".join(f"`{rt}` ({c})" for rt, c in rt_counts.items()))

        if validation.get("warnings"):
            with st.expander(f"⚠️ Warnings ({len(validation['warnings'])})"):
                for w in validation["warnings"][:20]:
                    st.warning(w)

        with st.expander("📦 View FHIR Bundle JSON", expanded=False):
            st.json(fhir_result.bundle)

    # ── Tab 5: Reconciliation ──
    with tab5:
        rc = st.columns(4)
        rc[0].metric("Score", f"{reconciliation.reconciliation_score:.0f}/100")
        rc[1].metric("Discrepancies", reconciliation.total_discrepancies)
        rc[2].metric("Revenue Impact", f"₹{reconciliation.estimated_revenue_impact:,.0f}")
        rc[3].metric("Status", "✅ Aligned" if reconciliation.reconciliation_score >= 80 else "⚠️ Review")

        if reconciliation.discrepancies:
            st.subheader("Discrepancies")
            disc_df = pd.DataFrame([{
                "Severity": d.severity.upper(),
                "Type": d.discrepancy_type.value.replace("_", " ").title(),
                "Description": d.description,
                "Impact": f"₹{d.revenue_impact:,.0f}" if d.revenue_impact else "—",
                "Action": d.suggested_action,
            } for d in reconciliation.discrepancies])
            st.dataframe(disc_df, use_container_width=True, hide_index=True)

        st.subheader("Recommendations")
        for i, rec in enumerate(reconciliation.recommendations, 1):
            st.info(f"**{i}.** {rec}")

    # ── Tab 6: Export ──
    with tab6:
        st.subheader("Download Results")
        c1, c2, c3 = st.columns(3)
        with c1:
            fhir_json = json.dumps(fhir_result.bundle, indent=2) if fhir_result.bundle else "{}"
            st.download_button("⬇️ FHIR Bundle (JSON)", fhir_json, f"fhir_bundle_{doc_id}.json", "application/json", use_container_width=True)
        with c2:
            full = {"document_id": doc_id, "document_type": r["doc_type"].value,
                    "extraction": extraction.model_dump(), "reconciliation": reconciliation.model_dump()}
            st.download_button("⬇️ Full Report (JSON)", json.dumps(full, indent=2, default=str), f"report_{doc_id}.json", "application/json", use_container_width=True)
        with c3:
            if reconciliation.discrepancies:
                import csv, io
                output = io.StringIO()
                writer = csv.writer(output)
                writer.writerow(["Type", "Severity", "Description", "Clinical Item", "Billing Item", "Action", "Revenue Impact"])
                for d in reconciliation.discrepancies:
                    writer.writerow([d.discrepancy_type.value, d.severity, d.description, d.clinical_item or "", d.billing_item or "", d.suggested_action, d.revenue_impact or 0])
                st.download_button("⬇️ Discrepancies (CSV)", output.getvalue(), f"discrepancies_{doc_id}.csv", "text/csv", use_container_width=True)


# ─── Main Logic ─────────────────────────────────────────────────────

if mode == "📄 Upload Document":
    uploaded = st.file_uploader("Upload a medical document", type=["pdf", "txt", "png", "jpg"])
    if uploaded:
        with st.spinner("Extracting text..."):
            if uploaded.name.lower().endswith(".txt"):
                text = uploaded.read().decode("utf-8", errors="replace")
            else:
                result = components["pdf_parser"].extract_text(file_bytes=uploaded.read())
                text = result["text"]
        if text and st.button("🚀 Run Pipeline", type="primary", use_container_width=True):
            doc_id = str(uuid.uuid4())[:8]
            start = time.time()
            with st.spinner("Processing..."):
                r = process_document(text, doc_id)
            elapsed = time.time() - start
            st.success(f"Pipeline complete in {elapsed:.1f}s")
            render_results(r, doc_id, elapsed)

elif mode == "📁 Batch Upload":
    uploaded_files = st.file_uploader("Upload multiple documents", type=["pdf", "txt"], accept_multiple_files=True)
    if uploaded_files and st.button("🚀 Process All", type="primary", use_container_width=True):
        batch_results = []
        progress = st.progress(0)
        for i, f in enumerate(uploaded_files):
            progress.progress((i + 1) / len(uploaded_files), text=f"Processing {f.name}...")
            try:
                if f.name.lower().endswith(".txt"):
                    text = f.read().decode("utf-8", errors="replace")
                else:
                    result = components["pdf_parser"].extract_text(file_bytes=f.read())
                    text = result["text"]
                doc_id = str(uuid.uuid4())[:8]
                r = process_document(text, doc_id)
                batch_results.append({
                    "File": f.name, "Type": r["doc_type"].value, "Diagnoses": len(r["clinical"].diagnoses),
                    "Procedures": len(r["clinical"].procedures), "FHIR Resources": r["fhir_result"].bundle["total"] if r["fhir_result"].bundle else 0,
                    "Recon Score": f"{r['reconciliation'].reconciliation_score:.0f}",
                    "Discrepancies": r["reconciliation"].total_discrepancies,
                    "Revenue Impact": f"₹{r['reconciliation'].estimated_revenue_impact:,.0f}",
                    "Status": "✅" if r["reconciliation"].reconciliation_score >= 80 else "⚠️",
                })
            except Exception as e:
                batch_results.append({"File": f.name, "Status": f"❌ {e}"})

        st.success(f"Processed {len(uploaded_files)} documents")
        st.dataframe(pd.DataFrame(batch_results), use_container_width=True, hide_index=True)

elif mode == "📝 Paste Text":
    text = st.text_area("Paste medical document text", height=300,
                        placeholder="Paste discharge summary, lab report, bill, or claim text here...")
    if text and st.button("🚀 Run Pipeline", type="primary", use_container_width=True):
        doc_id = str(uuid.uuid4())[:8]
        start = time.time()
        with st.spinner("Processing..."):
            r = process_document(text, doc_id)
        elapsed = time.time() - start
        st.success(f"Pipeline complete in {elapsed:.1f}s")
        render_results(r, doc_id, elapsed)

elif mode == "🧪 Demo Samples":
    sample_name = st.selectbox("Select a sample document", list(DEMO_SAMPLES.keys()))
    text = DEMO_SAMPLES[sample_name]

    with st.expander(f"📄 View: {sample_name}", expanded=False):
        st.text(text[:3000])

    if st.button("🚀 Run Pipeline", type="primary", use_container_width=True):
        doc_id = str(uuid.uuid4())[:8]
        start = time.time()
        progress = st.progress(0, "Starting pipeline...")
        progress.progress(15, "Step 1/4: Classifying document...")
        r = process_document(text, doc_id)
        progress.progress(100, "Complete!")
        elapsed = time.time() - start
        st.success(f"Pipeline complete in {elapsed:.1f}s — {r['doc_type'].value.replace('_', ' ').title()} ({r['confidence']:.0%} confidence)")
        render_results(r, doc_id, elapsed)
else:
    st.info("Select an input mode from the sidebar to begin.")
