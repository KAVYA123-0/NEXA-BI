from dotenv import load_dotenv
from openai import OpenAI
import os
import sqlite3
import matplotlib.pyplot as plt

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url="https://openrouter.ai/api/v1"
)


# -----------------------------------------
# AI: Natural Language -> SQL
# -----------------------------------------

def ask_ai(question):

    prompt = f"""
You are a Business Intelligence Agent.

Database table:

sales(
    id INTEGER,
    product TEXT,
    region TEXT,
    sales INTEGER,
    profit INTEGER
)

Convert the user's business question into SQLite SQL.

Rules:
- Return ONLY the SQL query.
- Use only SELECT statements.
- Use only the sales table.
- Do not use INSERT, UPDATE, DELETE, DROP or ALTER.

Question:
{question}
"""

    response = client.chat.completions.create(
        model="openrouter/free",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    sql = response.choices[0].message.content.strip()

    sql = sql.replace("```sql", "")
    sql = sql.replace("```", "")

    return sql.strip()


# -----------------------------------------
# SQL Validation
# -----------------------------------------

def validate_sql(sql):

    sql_lower = sql.lower().strip()

    # Must start with SELECT
    if not sql_lower.startswith("select"):
        return False

    forbidden_words = [
        "insert ",
        "update ",
        "delete ",
        "drop ",
        "alter ",
        "truncate ",
        "create ",
        "replace "
    ]

    for word in forbidden_words:

        if word in sql_lower:
            return False

    return True


# -----------------------------------------
# AI: Correct SQL Error
# -----------------------------------------

def correct_sql(question, wrong_sql, error):

    prompt = f"""
You are a SQL error correction assistant.

Database table:

sales(
    id INTEGER,
    product TEXT,
    region TEXT,
    sales INTEGER,
    profit INTEGER
)

User question:
{question}

Incorrect SQL:
{wrong_sql}

Database error:
{error}

Correct the SQL query.

Rules:
- Return ONLY the corrected SQLite SELECT query.
- Use only the sales table.
- Do not use INSERT, UPDATE, DELETE, DROP or ALTER.
"""

    response = client.chat.completions.create(
        model="openrouter/free",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    sql = response.choices[0].message.content.strip()

    sql = sql.replace("```sql", "")
    sql = sql.replace("```", "")

    return sql.strip()


# -----------------------------------------
# Execute SQL
# -----------------------------------------

def run_query(sql):

    conn = sqlite3.connect("business.db")

    cursor = conn.cursor()

    cursor.execute(sql)

    result = cursor.fetchall()

    conn.close()

    return result


# -----------------------------------------
# AI: Business Insight
# -----------------------------------------

def analyze_result(question, sql, result):

    prompt = f"""
You are a Business Intelligence Analyst.

User Question:
{question}

SQL Query:
{sql}

Database Result:
{result}

Analyze the result.

Give:
1. Direct answer
2. Important numbers
3. One useful business insight

Keep the answer short and simple.
"""

    response = client.chat.completions.create(
        model="openrouter/free",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response.choices[0].message.content.strip()


# -----------------------------------------
# Chart Generation
# -----------------------------------------

def create_chart(result):

    if len(result) < 2:

        print("\nNot enough data for a chart.")

        return

    labels = []

    values = []

    for row in result:

        labels.append(str(row[0]))

        values.append(row[1])

    plt.figure(figsize=(8, 5))

    plt.bar(labels, values)

    plt.xlabel("Category")

    plt.ylabel("Value")

    plt.title("Business Analysis")

    plt.xticks(rotation=30)

    plt.tight_layout()

    plt.savefig("business_chart.png")

    plt.show()

    print("\nChart saved as business_chart.png")


# -----------------------------------------
# Main Program
# -----------------------------------------

print("=" * 55)

print("       NATURAL LANGUAGE BUSINESS")
print("       INTELLIGENCE AGENT")

print("=" * 55)

print("Ask business questions using normal English.")

print("Type 'exit' to stop.")


while True:

    question = input("\nAsk your business question: ")


    # Exit
    if question.lower().strip() == "exit":

        print("\nAgent stopped.")

        break


    try:

        # ---------------------------------
        # Generate SQL
        # ---------------------------------

        sql = ask_ai(question)

        print("\n===== GENERATED SQL =====")

        print(sql)


        # ---------------------------------
        # Validate SQL
        # ---------------------------------

        if not validate_sql(sql):

            print("\nInvalid or unsafe SQL query.")

            print("The query was rejected.")

            continue


        # ---------------------------------
        # Execute SQL
        # ---------------------------------

        try:

            result = run_query(sql)

        except Exception as error:

            print("\n===== SQL ERROR =====")

            print(error)

            print("\nTrying to correct the SQL...")

            # ---------------------------------
            # Error Correction
            # ---------------------------------

            corrected_sql = correct_sql(
                question,
                sql,
                str(error)
            )

            print("\n===== CORRECTED SQL =====")

            print(corrected_sql)


            # Validate corrected SQL

            if not validate_sql(corrected_sql):

                print("\nCorrected query is unsafe.")

                continue


            # Try corrected query

            try:

                result = run_query(corrected_sql)

                sql = corrected_sql

                print("\nSQL corrected successfully!")

            except Exception as second_error:

                print("\nSQL correction failed.")

                print(second_error)

                continue


        # ---------------------------------
        # Display Result
        # ---------------------------------

        print("\n===== DATABASE RESULT =====")


        if result:

            for row in result:

                print(row)


            # ---------------------------------
            # Business Insight
            # ---------------------------------

            print("\n===== BUSINESS INSIGHT =====")

            insight = analyze_result(
                question,
                sql,
                result
            )

            print(insight)


            # ---------------------------------
            # Chart
            # ---------------------------------

            print("\n===== CHART =====")

            create_chart(result)


        else:

            print("No data found.")


    except Exception as error:

        print("\n===== ERROR =====")

        print(error)