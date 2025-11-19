DROP VIEW IF EXISTS parsed_minio_output_images;

CREATE OR REPLACE VIEW parsed_minio_output_images AS
SELECT
    e->'s3'->'bucket'->>'name' AS bucket_name,
    replace(e->'s3'->'object'->>'key', '%2F', '/') AS full_path,
    key_parts[1] AS year,
    key_parts[2] AS month,
    key_parts[3] AS day,
    key_parts[4] AS patient_folder,
    key_parts[5] AS angle_type,
    key_parts[6] AS filename,
    split_part(key_parts[6], '.', 2) AS file_extension,
    e->'s3'->'object'->>'size' AS size,
    e->'s3'->'object'->>'contentType' AS content_type,
    e->>'eventName' AS event_name,
    e->>'eventTime' AS event_time,

    CASE
        WHEN key_parts[6] ILIKE '%-raw%' THEN 'raw'
        WHEN key_parts[6] ILIKE '%-dyed%' THEN 'dyed'
        ELSE 'unknown'
    END AS stage
	
FROM (
    SELECT jsonb_array_elements(value->'Records') AS e
    FROM events
) sub,
LATERAL (
    SELECT string_to_array(replace(e->'s3'->'object'->>'key', '%2F', '/'), '/') AS key_parts
) kp;


select * from parsed_minio_output_images;