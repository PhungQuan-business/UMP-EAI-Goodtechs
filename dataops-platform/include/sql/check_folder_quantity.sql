DROP VIEW IF EXISTS check_folder_quantity_view;

CREATE OR REPLACE VIEW check_folder_quantity_view AS
SELECT
    patient_folder,
    COUNT(DISTINCT angle_type) AS folder_count,
    CASE
        WHEN COUNT(DISTINCT angle_type) = 9 THEN '✅ OK'
        ELSE '❌ Not OK'
    END AS status
FROM parsed_minio_output_images
GROUP BY patient_folder;

select * from check_folder_quantity_view;
