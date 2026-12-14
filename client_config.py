"""Candidate profiles, search roles and keyword lists.

Add a new client by adding one entry in CANDIDATE_ROLES and one in CLIENTS
under the same key.
"""

CANDIDATE_ROLES = {
    "jane_doe": {
        "primary_role": "Java Developer",
        "search_roles": ["Java Developer", "Java Full Stack Developer"],
        "exclusion_keywords": ["hotlist", "fulltime only", "no c2c", "w2 only"],
    },
}

CLIENTS = {
    "jane_doe": {
        "name": "Jane Doe",
        "email": "janedoe@example.com",
        "lead_email": "",
        "phone": "555-019-2834",
        "linkedin": "https://www.linkedin.com/in/janedoe",
        "location": "Dallas, TX",
        "relocation": "Yes",
        "work_auth": "H1B",
        "availability": "Immediate",
        "experience": "5+ Years",
        "resume_candidates": ["clients/jane_doe_resume.docx"],
        # module name of a custom resume parser, e.g. "jane_customizer"
        "customizer": None,
    },
}

# Posts from bench sales people who are selling candidates, not hiring
BENCH_PHRASES = [
    "on my bench", "our bench", "bench sales", "candidate available",
    "consultant available", "available consultants", "available candidates",
    "marketing my consultant", "hotlist", "hot list",
]

NON_USA_INDICATORS = [
    "india", "pune", "noida", "bangalore", "bengaluru", "hyderabad", "chennai",
    "mumbai", "gurgaon", "gurugram", "delhi", "canada", "toronto", "vancouver",
    "mississauga", "united kingdom", "london", "mexico", "brazil", "poland",
    "philippines", "australia", "germany", "singapore", "dubai",
]

USA_TERMS = [
    "usa", "united states", "u.s.", "new york", "new jersey", "dallas", "austin",
    "houston", "plano", "irving", "chicago", "atlanta", "charlotte", "phoenix",
    "seattle", "boston", "denver", "san francisco", "san jose", "los angeles",
    "tampa", "columbus", "jersey city", "california", "texas", "florida",
    "virginia", "georgia", "illinois", "arizona", "north carolina",
]

US_STATE_CODES = (
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS "
    "MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV "
    "WI WY DC"
).split()

# If a job title contains one of these and the candidate's roles do not,
# the post is marked as mismatched_role
OTHER_DOMAINS = [
    "devops", "qa", "tester", "sdet", "salesforce", "sap", "data engineer",
    "data scientist", "network", "scrum master", "business analyst", ".net",
    "android", "ios", "servicenow", "workday",
]

JD_KEYWORDS = [
    "Java", "Spring Boot", "Spring", "Microservices", "Hibernate", "REST API",
    "Kafka", "RabbitMQ", "Python", "Django", "Flask", "FastAPI", "JavaScript",
    "TypeScript", "React", "Angular", "Vue", "Node.js", "Express", "HTML",
    "CSS", "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Jenkins",
    "Terraform", "Ansible", "CI/CD", "Git", "Linux", "PostgreSQL", "MySQL",
    "Oracle", "MongoDB", "Cassandra", "Redis", "Elasticsearch", "SQL", "NoSQL",
    "GraphQL", "Golang", "Scala", "C#", "C++", "Spark", "Hadoop", "Airflow",
    "Snowflake", "Databricks", "Tableau", "Power BI", "Pandas", "NumPy",
    "TensorFlow", "PyTorch", "Machine Learning", "NLP", "Selenium", "JUnit",
    "Maven", "Gradle", "JIRA", "Agile", "OAuth", "Lambda",
]
