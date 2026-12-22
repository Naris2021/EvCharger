SELECT 
    TRIM(TRAILING ' | ' FROM CONCAT_WS(' | ',
        COALESCE(external_id, station_id, ''),
        COALESCE(name, ''),
        COALESCE(provider, 'อื่นๆ'),
        COALESCE(kw::text, '120') || ' kW',
        COALESCE(lat::text, ''),
        COALESCE(lon::text, ''),
        NULLIF(TRIM(address), '')
    )) AS station_text_line
FROM public.ev_stations
ORDER BY provider, name;
