nlq_and_gold_standard_sql = [
    ("How many beneficiaries are there?","SELECT COUNT(*) FROM beneficiaries;"),
    ("What percentage of beneficiaries have never used their coverage?",
     "SELECT COUNT(CASE WHEN has_received_treatment = FALSE THEN 1 END) * 100.0 / COUNT(*) FROM beneficiaries;"),
    ("Which healthcare providers submit the most claims?",
     "SELECT hp.name, COUNT(c.id) AS total_claims FROM claims AS c JOIN health_care_providers AS hp ON c.health_care_provider_id = hp.id GROUP BY hp.name ORDER BY total_claims DESC;"),
]