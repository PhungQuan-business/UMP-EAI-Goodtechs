import streamlit as st
from datetime import date
import psycopg2
import pandas as pd
from io import BytesIO
from PIL import Image
import boto3
from botocore.client import Config

# ----------------- DATABASE CONNECTION -----------------
def get_connection():
    return psycopg2.connect(
        host="192.168.88.50",     # change if needed
        database="postgres",
        user="myuser",
        password="mypassword"
    )

# ----------------- QUERY FUNCTIONS -----------------
def get_patient_folders():
    conn = get_connection()
    query = "SELECT DISTINCT patient_folder FROM parsed_minio_output_images ORDER BY patient_folder;"
    df = pd.read_sql(query, conn)
    # df = df.sort_values(by='patient_folder')
    conn.close()
    return df['patient_folder'].tolist()

def get_images(patient_folder, stage):
    conn = get_connection()
    query = """
        SELECT filename, bucket_name, full_path
        FROM parsed_minio_output_images
        WHERE patient_folder = %s AND stage = %s
        LIMIT 9;
    """
    df = pd.read_sql(query, conn, params=(patient_folder, stage))
    df = df.sort_values(by='filename', ascending=False)
    print(df)
    conn.close()
    return df

# ----------------- MINIO CLIENT -----------------
def get_minio_client():
    return boto3.client(
        "s3",
        endpoint_url="http://192.168.88.50:9000",   # change to your MinIO endpoint
        aws_access_key_id="minio",         # change to your key
        aws_secret_access_key="minio123",     # change to your secret
        region_name="us-east-1"
    )

# ----------------- STREAMLIT UI -----------------
st.title("🩺 Patient Image Viewer")

st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to", ["View Patient imgaes", "Upload Patient Images"])

if page == "View Patient imgaes":
    # put your DataFrame sorting + display code here

    # Dropdown for patient folder
    patient_folders = get_patient_folders()
    selected_patient = st.selectbox("Select Patient Folder", patient_folders)

    # Hard-coded stage dropdown
    selected_stage = st.selectbox("Select Stage", ["raw", "dyed"])

    if st.button("Apply"):
        df = get_images(selected_patient, selected_stage)

        if df.empty:
            st.warning("No images found for this selection.")
        else:
            s3 = get_minio_client()
            cols = st.columns(3)

            for i, row in df.iterrows():
                bucket = row["bucket_name"]
                key = row["full_path"]

                try:
                    obj = s3.get_object(Bucket=bucket, Key=key)
                    img_bytes = obj["Body"].read()
                    img = Image.open(BytesIO(img_bytes))
                    img = img.resize((2048, 1500))  # fixed size

                    with cols[i % 3]:
                        st.image(img, caption=row["filename"])
                except Exception as e:
                    st.error(f"Error loading {row['filename']}: {e}")

elif page == "Upload Patient Images":
        import streamlit as st
        from datetime import date

        st.set_page_config(page_title="Patient Image Uploader", layout="wide")

        st.title("🧑‍⚕️ Patient Image Upload")

        # --------------------------
        # Patient Information Section
        # --------------------------
        st.header("Patient Information")
        with st.form("patient_form"):
            col1, col2 = st.columns(2)
            with col1:
                full_name = st.text_input("Full Name")
                dob = st.date_input("Date of Birth", value=date(2000, 1, 1))
                address = st.text_area("Address")
            with col2:
                phone = st.text_input("Phone Number")
                other_info = st.text_area("Other Information")
            submitted = st.form_submit_button("Save Patient Info")
            if submitted:
                st.success("✅ Patient information saved!")

        # --------------------------
        # Image Upload Grids
        # --------------------------
        angles = [
            ["Frontal Intraoral View", "Frontal Upper Intraoral Oblique View", "Frontal Lower Oblique Intraoral View"],
            ["Left Intraoral Views", "Left Upper Oblique Intraoral Views", "Left Lower Oblique Intraoral Views"],
            ["Right Intraoral Views", "Right Upper Oblique Intraoral Views", "Right Lower Oblique Intraoral Views"]
        ]

        def upload_grid(stage_name):
            
            st.subheader(stage_name)
            for row in angles:
                cols = st.columns(3)
                for col, angle in zip(cols, row):
                    with col:
                        # Save the uploaded file object
                        img_file = st.file_uploader(
                            f"{angle}",
                            type=["jpg", "jpeg", "png"],
                            key=f"{stage_name}_{angle}",
                        )
                        # ✅ Preview the image if uploaded
                        if img_file is not None:
                            st.image(img_file, width=200)

        # Stage 1 (Before dye)
        upload_grid("Stage 1: Before Applying Dye")

        # Stage 2 (After dye)
        upload_grid("Stage 2: After Applying Dye")
