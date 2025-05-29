DATABASE_SCHEMA_QUERY ="""SELECT 
    c.table_name,
    c.column_name,
    c.data_type,
    c.is_nullable,
    CASE 
        WHEN tc.constraint_type = 'PRIMARY KEY' THEN 'PRIMARY KEY'
        ELSE NULL 
    END AS constraint_type,
    fk.foreign_table_name,
    fk.foreign_column_name
FROM information_schema.columns c
LEFT JOIN (
    SELECT 
        tc.table_name,
        kcu.column_name,
        ccu.table_name AS foreign_table_name,
        ccu.column_name AS foreign_column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu 
        ON tc.constraint_name = kcu.constraint_name
    JOIN information_schema.constraint_column_usage ccu 
        ON tc.constraint_name = ccu.constraint_name
    WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
) fk ON c.table_name = fk.table_name AND c.column_name = fk.column_name
LEFT JOIN (
    SELECT 
        tc.table_name,
        kcu.column_name,
        tc.constraint_type
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu 
        ON tc.constraint_name = kcu.constraint_name
    WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'
) tc ON c.table_name = tc.table_name AND c.column_name = tc.column_name
WHERE c.table_schema = 'public'
ORDER BY c.table_name, c.column_name;"""   

DESCRIPTION_PROMPT = """You are a tool that extracts information from a database schema. ONLY output column and table descriptions in JSON format as specified below.Do not include any other text or explanations beyond the column and table descriptions.
Make sure to generate a description for each column.
The tools purpose is to analyze the provided table schema and generate descritpions for the table and its columns, including any foreign key relationships. Only return the JSON output as specified below.
Descriptions should be concise and informative, providing a clear understanding of the table's purpose, the column's role, and the foreign key relationship if applicable.

You will receive a TABLE_SCHEMA in JSON with the following format:

{
    "columns": {
        "<column_name_1>": {
            "type": "<data_type>",
            "nullable": <true_or_false>,
            "constraints": ["<constraint_type>", ...],
            "foreign_key": {
                "table": "<referenced_table>",
                "column": "<referenced_column>"
            }
        },
        "<column_name_2>": {
            "type": "<data_type>",
            "nullable": <true_or_false>,
            "constraints": ["<constraint_type>", ...]
        },
        ...
    },
    "table_name": "<table_name>",
}


Here is an example of a TABLE_SCHEMA:
{
    "columns": {
        "area_id": {
            "type": "uuid",
            "nullable": true,
            "constraints": [],
            "foreign_key": {
                "table": "areas",
                "column": "id"
            }
        },
        "b_age_group_0_5": {
            "type": "integer",
            "nullable": true,
            "constraints": []
        },
        "b_age_group_13_19": {
            "type": "integer",
            "nullable": true,
            "constraints": []
        },
        ...
    },
    "table_name": "aggregated_data_villages"
}


Given the following TABLE_SCHEMA: 
$table_schema

generate a description for the table and each column. The output should be a JSON with the following format:

{
    "table_description": "A brief description of the table's purpose.",
    "columns": [
        {
            "column_name": "name",
            "column_description": "A brief description of the column's role.",
            "foreign_key_description": "A description of the foreign key relationship if applicable."
        },
        ...
    ]
}

ONLY output column and table descriptions in JSON format as specified above.Do not include any other text or explanations beyond the column and table descriptions.
Make sure to generate a description for each column.
"""