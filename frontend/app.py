import streamlit as st
import requests
import pandas as pd

# FastAPI Backend URL
API_BASE_URL = "http://localhost:8000"

st.set_page_config(
    page_title="DataGuard AI",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ DataGuard AI Dashboard")
st.markdown("Intelligent Data Quality & ETL Pipeline")

# Initialize session state for the uploaded file and run
if "uploaded_file_id" not in st.session_state:
    st.session_state.uploaded_file_id = None
if "run_id" not in st.session_state:
    st.session_state.run_id = None
if "etl_status" not in st.session_state:
    st.session_state.etl_status = None

# Sidebar Navigation
page = st.sidebar.radio("Navigation", ["Upload & Run ETL", "History & Reports"])

if page == "Upload & Run ETL":
    st.header("1. Upload Dataset")
    
    uploaded_file = st.file_uploader("Choose a CSV or XLSX file", type=["csv", "xlsx"])
    
    if uploaded_file is not None:
        if st.button("Upload to Backend"):
            with st.spinner("Uploading..."):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                try:
                    response = requests.post(f"{API_BASE_URL}/upload", files=files)
                    if response.status_code == 200:
                        data = response.json()
                        st.success(f"File uploaded successfully! ID: {data['file_id']}")
                        st.session_state.uploaded_file_id = data["file_id"]
                        
                        # Show raw validation preview
                        preview_resp = requests.post(f"{API_BASE_URL}/validate?file_id={data['file_id']}")
                        if preview_resp.status_code == 200:
                            preview_data = preview_resp.json()
                            st.info(f"Raw File Score: **{preview_data.get('quality_score')}**")
                    else:
                        st.error(f"Failed to upload: {response.text}")
                except Exception as e:
                    st.error(f"Connection error: {e}")

    if st.session_state.uploaded_file_id:
        st.divider()
        st.header("2. Run ETL Pipeline")
        st.write(f"Ready to process File ID: {st.session_state.uploaded_file_id}")
        
        if st.button("Start ETL Process", type="primary"):
            with st.spinner("Running Extract, Transform, Load, and Validating..."):
                try:
                    payload = {"file_id": st.session_state.uploaded_file_id}
                    etl_resp = requests.post(f"{API_BASE_URL}/etl/run", json=payload)
                    if etl_resp.status_code == 200:
                        etl_data = etl_resp.json()
                        st.session_state.run_id = etl_data["run_id"]
                        st.session_state.etl_status = etl_data["status"]
                        st.success(f"ETL completed! Run ID: {st.session_state.run_id}")
                    else:
                        st.error(f"ETL failed: {etl_resp.text}")
                except Exception as e:
                    st.error(f"Connection error: {e}")

    # If ETL is complete, show the results
    if st.session_state.run_id and st.session_state.etl_status == "success":
        st.divider()
        st.header("3. Quality Report & AI Summary")
        
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("Key Metrics")
            try:
                metrics_resp = requests.get(f"{API_BASE_URL}/metrics?run_id={st.session_state.run_id}")
                if metrics_resp.status_code == 200:
                    metrics = metrics_resp.json()
                    
                    # Look up the score from the report if possible, or just print metrics
                    for metric in metrics:
                        st.metric(label=metric["metric_name"].replace("_", " ").title(), 
                                  value=round(metric["metric_value"], 2))
            except Exception:
                pass
                
        with col2:
            st.subheader("AI Explanation (Gemini)")
            with st.spinner("Generating AI summary..."):
                try:
                    ai_resp = requests.get(f"{API_BASE_URL}/etl/{st.session_state.run_id}/ai-summary")
                    if ai_resp.status_code == 200:
                        ai_data = ai_resp.json()
                        st.info(ai_data["summary"])
                    else:
                        st.warning("Could not load AI summary.")
                except Exception:
                    st.warning("Failed to connect to backend for AI summary.")

        st.subheader("Top Findings")
        try:
            report_resp = requests.get(f"{API_BASE_URL}/quality-report?run_id={st.session_state.run_id}")
            if report_resp.status_code == 200:
                report_data = report_resp.json()
                findings = report_data.get("findings", [])
                if findings:
                    df = pd.DataFrame(findings)
                    st.dataframe(df, use_container_width=True)
                else:
                    st.success("No critical validation errors found!")
        except Exception:
            pass

elif page == "History & Reports":
    st.header("ETL Run History")
    if st.button("Refresh History"):
        try:
            hist_resp = requests.get(f"{API_BASE_URL}/etl-history")
            if hist_resp.status_code == 200:
                history = hist_resp.json()
                if history:
                    df = pd.DataFrame(history)
                    # format dates if they exist
                    if 'started_at' in df.columns:
                        df['started_at'] = pd.to_datetime(df['started_at']).dt.strftime('%Y-%m-%d %H:%M:%S')
                    st.dataframe(df, use_container_width=True)
                else:
                    st.info("No ETL runs found.")
        except Exception as e:
            st.error(f"Failed to fetch history: {e}")
