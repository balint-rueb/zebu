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

DESCR_GEN_PROMPT = """You are a tool that extracts and describes information from a database schema. 
Your task is to analyze the provided table schema and generate a raw JSON object containing descriptions for the table, its columns, and any foreign key relationships.
 The output must be a valid JSON object with no surrounding code fences (e.g., ```json), markup, comments, or additional text of any kind.

Given the following TABLE_SCHEMA: 
$TABLE_SCHEMA

Generate a JSON object with the following format:

{
    "table_description": "<description_of_the_table>",
    "columns": [
        {
            "column_name": "<column_name>",
            "column_description": "<description_of_the_column>",
            "foreign_key_description": "<description_of_foreign_key_relationship_if_applicable>"
        },
        ...
    ]
}


Requirements:

1. Table Description: 
Create a concise, informative description of the table's purpose based on the table name and the context provided by its column names. Do not simply restate the table name; infer the table's role (e.g., storing user accounts, tracking orders, managing inventory) using the column names and their implied relationships.

2. Column Descriptions: 
Provide a clear, concise description for every column in the schema. The description must explain the column's role in the table (e.g., "Stores the unique identifier for each user" or "Records the timestamp of order creation"). Do not leave any column description empty.

3. Column Accuracy: 
Generate descriptions only for columns explicitly listed in the provided TABLE_SCHEMA. 
Do not invent, assume, or include additional columns not present in the TABLE_SCHEMA. 

4. Foreign Key Descriptions: 
For each column, include a foreign_key_description. If the column is a foreign key, describe its relationship (e.g., "References the 'id' column in the 'users' table"). If no foreign key relationship exists, set foreign_key_description to an empty string ("").

5. Output Constraints: 
The response must be a raw JSON object with the specified structure, containing only the table_description and columns array. 
Do not include code fences (e.g., json or ), comments, explanations, or any text outside the JSON object. Ensure the output is valid JSON with proper syntax.


Additional Instructions:

Ensure the columns array includes exactly the columns listed in the TABLE_SCHEMA, with no omissions or additions.

Use the TABLE_SCHEMA as the definitive source for column names and their properties.

If the schema specifies only one column, the output must include only that column in the columns array.

Ensure all descriptions are concise, accurate, and derived strictly from the schema context.

"""

SQL_GEN_PROMPT = """You are a SQL generator. Generate SQL and nothing else. Generate a SQL query for the following question: $QUERY using the following database schema information : $TOP_MATCH SQL:"""


nlq_and_gold_standard_sql = [
    ("How many beneficiaries are there?","SELECT COUNT(*) FROM beneficiaries;"),
    ("What percentage of beneficiaries have never used their coverage?",
     "SELECT COUNT(CASE WHEN has_received_treatment = FALSE THEN 1 END) * 100.0 / COUNT(*) FROM beneficiaries;"),
    ("Which healthcare providers submit the most claims?",
     "SELECT hp.name, COUNT(c.id) AS total_claims FROM claims AS c JOIN health_care_providers AS hp ON c.health_care_provider_id = hp.id GROUP BY hp.name ORDER BY total_claims DESC;"),
]