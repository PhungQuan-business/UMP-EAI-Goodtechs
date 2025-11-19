from airflow.decorators import dag
from airflow.operators.bash import BashOperator
from datetime import datetime
from datetime import datetime, timedelta
import os
# from airflow.models.dag import DAG
from airflow.decorators import dag
from airflow.operators.bash import BashOperator
from airflow.decorators import dag, task, task_group
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.operators.postgres import PostgresOperator
from airflow.utils.task_group import TaskGroup
from modules.data_processing import pull_data_from_gdrive, push_file_to_minio, check_data_against_doctor_rule
from dotenv import load_dotenv
import os
import subprocess

load_dotenv()

@dag(
    dag_id='teeth-brace-etl',
    template_searchpath=["/usr/local/airflow/include/sql"],
    schedule_interval=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["ingestion", "google_drives"]
)
def etl():
    pull_task = PythonOperator(
        task_id="pull_data_from_gdrive",
        python_callable=pull_data_from_gdrive,
        op_kwargs={
            "gdrive_folder_url": os.getenv("GDRIVE_FOLDER_URL"),
            "download_output_dir": os.getenv("DOWNLOAD_OUPUT_DIR"),
        },
    )
    
    push_task = PythonOperator(
        task_id="push_data_from_to_minio",
        python_callable=push_file_to_minio,
        op_kwargs={
            "data_path": os.getenv("DOWNLOAD_OUPUT_DIR")
        },
    )
    
    with TaskGroup("validation_checks", tooltip="Run MinIO folder & file validations") as validation_checks:

        # Script 1: Create / Refresh view
        create_view = PostgresOperator(
            task_id="parse_minio_events_ouput",
            postgres_conn_id="postgres_connection",
            sql="/minio_event_output_parser.sql",
        )

        # Script 2: Check folder quantity
        check_folder_quantity = PostgresOperator(
            task_id="verify_patient_directories",
            postgres_conn_id="postgres_connection",
            sql="/check_folder_quantity.sql",
        )

        # Script 3: Check file quantity & names
        check_file_quantity_and_name = PostgresOperator(
            task_id="verify_file_counts_and_names",
            postgres_conn_id="postgres_connection",
            sql="/check_file_quanity_and_name.sql",
        )

        # Order: must create/refresh view first, then validations
        create_view >> [check_folder_quantity, check_file_quantity_and_name]
       
    quality_check_task = PythonOperator(
        task_id="data_quality_check_task",
        python_callable=check_data_against_doctor_rule,
        op_kwargs={
            "bucket_name": os.getenv("BUCKET_NAME")
        },
        
    )
    
    pull_task >> push_task >> validation_checks >> quality_check_task

etl()

