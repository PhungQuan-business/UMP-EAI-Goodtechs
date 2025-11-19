import logging
from airflow.hooks.base import BaseHook
from airflow.providers.postgres.hooks.postgres import PostgresHook
import boto3
import os
from sqlalchemy.engine import create_engine

logger = logging.getLogger(__name__)

def _get_minio_connection(conn_id: str = "minio_connection"):
    """
    Establish a connection to MinIO/S3 using an Airflow connection and boto3.

    Args:
        conn_id (str): The Airflow connection ID for MinIO.

    Returns:
        boto3.client: An S3-compatible client (for MinIO).
    """
    try:
        conn = BaseHook.get_connection(conn_id)
        extras = conn.extra_dejson

        endpoint_url = extras.get("endpoint_url", "http://minio:9000")
        access_key = conn.login
        secret_key = conn.password

        s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        return s3_client

    except Exception as e:
        logger.error(
            f"Failed to establish MinIO connection using Airflow connection '{conn_id}': {e}"
        )
        raise RuntimeError(f"Could not connect to MinIO: {e}") from e


def _put_file_to_minio(bucket_name, object_path, local_file_path, content_type="application/octet-stream"):
    """
    Upload local file to MinIO bucket using boto3.

    Args:
        bucket_name (str): Name of MinIO bucket.
        object_path (str): Path (key) in MinIO bucket.
        local_file_path (str): Local file path to upload.
        content_type (str): MIME type of the file.

    Returns:
        dict: Upload metadata (bucket, key).
    """
    s3_client = _get_minio_connection()

    # Ensure bucket exists
    try:
        s3_client.head_bucket(Bucket=bucket_name)
    except Exception:
        logger.info(f"Bucket {bucket_name} does not exist. Creating it.")
        s3_client.create_bucket(Bucket=bucket_name)

    # Upload file
    try:
        s3_client.upload_file(
            Filename=local_file_path,
            Bucket=bucket_name,
            Key=object_path,
            # ExtraArgs={"ContentType": content_type}
        )
        logger.info(f"Uploaded {local_file_path} → s3://{bucket_name}/{object_path}")
        return {
            "bucket": bucket_name,
            "object": object_path,
        }
    except Exception as e:
        logger.error(f"Failed to upload file {local_file_path}: {e}")
        raise

def _get_postgres_connection(conn_id: str = "postgres_connection"):
    """
    Establish a connection to a PostgreSQL database using Airflow's PostgresHook.

    Args:
        conn_id (str): The Airflow connection ID for the PostgreSQL database (default: "postgres_connection").

    Returns:
        tuple: A tuple containing:
            - PostgresHook: The instantiated hook for running SQL queries.
            - connection: A raw psycopg2 connection object (for use with cursors, transactions, etc.)

    Raises:
        RuntimeError: If the connection could not be established.
    """
    try:
        hook = PostgresHook(postgres_conn_id=conn_id)
        conn = hook.get_conn()
        uri = hook.get_uri()
        engine = create_engine(uri)
        
        return hook, conn, engine
    except Exception as e:
        logger.error(
            f"Failed to establish PostgreSQL connection using '{conn_id}': {e}")
        raise RuntimeError(
            f"Could not connect to PostgreSQL via Airflow connection '{conn_id}'") from e