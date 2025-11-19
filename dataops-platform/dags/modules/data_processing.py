import os
import subprocess
from dotenv import load_dotenv
import gdown
from modules.utlis import _put_file_to_minio, _get_minio_connection, _get_postgres_connection
import cv2
import numpy as np
import os
from PIL import Image
import imagehash
from skimage.metrics import structural_similarity as ssim
import pandas as pd

load_dotenv()
GOOGLE_DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID")
BUCKET_NAME = os.getenv("BUCKET_NAME")
print(GOOGLE_DRIVE_FOLDER_ID)

def pull_data_from_gdrive(gdrive_folder_url, download_output_dir, **context):

        os.makedirs(download_output_dir, exist_ok=True)
        print("this is the url", gdrive_folder_url)
        gdown.download_folder(url=gdrive_folder_url, output=download_output_dir, quiet=False)
        # gdown.download_folder(id=gdrive_folder_id, output=download_output_dir, quiet=False)
        print(f"Downloaded folder {gdrive_folder_url} to {download_output_dir}")
    
def push_file_to_minio(data_path):
    from datetime import datetime
    import os

    now = datetime.now()
    prefix = f"{now.year}/{now.month:02d}/{now.day:02d}"

    for patient_folder in os.listdir(data_path):
        patient_path = os.path.join(data_path, patient_folder) # lấy path của các folder bệnh nhân
        if os.path.isdir(patient_path):
            for root, dirs, files in os.walk(patient_path):
                for file in files:
                    local_path = os.path.join(root, file)
                    rel_path = os.path.relpath(local_path, data_path)
                    s3_key = f"{prefix}/{rel_path}"
                    
                    _put_file_to_minio(
                        bucket_name=BUCKET_NAME, 
                        object_path=s3_key, 
                        local_file_path=local_path)


# ---------- QC FUNCTIONS ----------

def _check_sharpness(img, threshold=12):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    score = cv2.Laplacian(gray, cv2.CV_64F).var()
    return score, score >= threshold

# threshold = 8.0
def _check_snr(img, threshold=8):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mean = np.mean(gray)
    std = np.std(gray)
    snr = 20 * np.log10(mean / std) if std > 0 else 0
    return snr, snr >= threshold


def _check_exposure(img, low=5, high=95):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    p_low, p_high = np.percentile(gray, [low, high])
    return (p_low > 0 and p_high < 255), (p_low, p_high)


def _check_white_balance(img, tolerance=0.25):
    avg_rgb = img.mean(axis=(0,1))  # BGR
    ratios = avg_rgb / avg_rgb.mean()
    deviation = np.max(np.abs(ratios - 1))
    return deviation <= tolerance, deviation

def _check_metadata(img_path, required_ext=[".jpg",".jpeg",".png",".JPG",".JPEG",".PNG"]):
    _, ext = os.path.splitext(img_path)
    return ext in required_ext, ext


# ---------- MAIN PIPELINE ----------

def _run_qc(image_paths):
    results = []
    seen_hashes = []
    s3_client = _get_minio_connection()
    
    for object_path in image_paths:
        obj = s3_client.get_object(Bucket=BUCKET_NAME, Key=object_path)
        img_bytes = obj["Body"].read()
        if img_bytes is None:
            results.append({
                "file": object_path,
                "status": "FAIL (cannot read image)"
            })
            continue

        image = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        # Run QC checks
        sharpness_score, sharp_ok = _check_sharpness(image_rgb)
        snr_score, snr_ok = _check_snr(image_rgb)
        exposure_ok, exposure_vals = _check_exposure(image_rgb)
        wb_ok, wb_ratios = _check_white_balance(image_rgb)
        meta_ok, ext = _check_metadata(object_path)
        
        overall = all([sharp_ok, snr_ok, exposure_ok, wb_ok, meta_ok])

        results.append({
            "full_path": object_path,
            "sharpness": round(sharpness_score,2),
            "sharp_pass": sharp_ok,
            "snr": round(snr_score,2),
            "snr_pass": snr_ok,
            "exposure_pass": exposure_ok,
            "wb_pass": wb_ok,
            # "wb_ratios": [round(x,2) for x in wb_ratios],
            "wb_ratios": round(wb_ratios,2),
            "ext": ext,
            "metadata_pass": meta_ok,
            "overall_pass": overall
        })

    return pd.DataFrame(results)

def _upload_to_postgres(qc_result):
    hook, conn, engine = _get_postgres_connection()
    qc_result.to_sql(
        "image_qc_results",   # table name
        engine,
        if_exists="append",   # 'replace' if you want to overwrite
        index=False
    )
    
    print("Data uploaded successfully!")
    
def check_data_against_doctor_rule(bucket_name):
    """
    Retrieves the paths (keys) of all objects in a MinIO bucket.
    """
    object_paths = []
    s3_client = _get_minio_connection()
    paginator = s3_client.get_paginator('list_objects_v2')
    pages = paginator.paginate(Bucket=bucket_name)

    for page in pages:
        if 'Contents' in page:
            for obj in page['Contents']:
                object_paths.append(obj['Key'])
                
    qc_result = _run_qc(object_paths)
    _upload_to_postgres(qc_result)
