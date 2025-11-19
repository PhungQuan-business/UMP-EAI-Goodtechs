SELECT 
    patient_folder,
    ARRAY_AGG(full_path ORDER BY full_path) AS files
FROM public.parsed_minio_output_images
WHERE patient_folder = 'P0001-Bui-Thao-Chi'
GROUP BY patient_folder;
