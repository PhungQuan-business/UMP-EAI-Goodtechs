DROP VIEW IF EXISTS check_file_quantity_and_filename_view;

CREATE OR REPLACE VIEW check_file_quantity_and_filename_view AS
SELECT patient_folder,
       angle_type,
       COUNT(*) AS image_count,
       ARRAY_AGG(filename) AS files,
       CASE
           WHEN COUNT(*) = 2
                AND BOOL_OR(filename ILIKE '%-raw.jpg')
                AND BOOL_OR(filename ILIKE '%-dyed.jpg')
                THEN 'PASS'
           ELSE 'FAIL'
       END AS check_status,
       CASE
           WHEN COUNT(*) <> 2 THEN '❌ Not enough files (must be 2)'
           WHEN NOT BOOL_OR(filename ILIKE '%-raw.jpg') THEN '❌ Missing -raw.jpg file'
           WHEN NOT BOOL_OR(filename ILIKE '%-dyed.jpg') THEN '❌ Missing -dyed.jpg file'
           ELSE '✅ OK'
       END AS validation_result
FROM parsed_minio_output_images
GROUP BY patient_folder, angle_type;
