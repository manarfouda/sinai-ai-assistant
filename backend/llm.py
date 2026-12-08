
import os
from dotenv import load_dotenv
from groq import Groq

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found in .env file")

client = Groq(api_key=GROQ_API_KEY)

def translate_question_for_search(question):

    arabic_chars = any(
        '\u0600' <= char <= '\u06FF'
        for char in question
    )

    if not arabic_chars:
        return question

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Translate the user's question into English "
                        "for searching a university regulation document. "
                        "Preserve its exact meaning. Return only the "
                        "translated question without explanations."
                    )
                },
                {
                    "role": "user",
                    "content": question
                }
            ],
            temperature=0
        )

        translated = response.choices[0].message.content

        if translated and translated.strip():
            return translated.strip()

        return question

    except Exception as error:
        print("Translation Error:", error)
        return question


MODEL_NAME = "openai/gpt-oss-20b"


def generate_answer(question, retrieved_chunks):

    if not retrieved_chunks:
        return "المعلومات المطلوبة غير موجودة في اللائحة."

    context = ""

    for chunk in retrieved_chunks:
        context += f"\nPage {chunk['page']}:\n{chunk['text']}\n"

    prompt = f"""
You are a University Regulations Assistant for Sinai University.

Answer using ONLY the provided regulation context.

Rules:
1. Answer using ONLY the provided university regulation context.
2. Never invent or assume information.
3. Answer in the same language as the student's question.
4. Use clear, professional, academic language.
5. Use plain text formatting only.
6. Do not include page numbers, references, citations, or source information.
7. If the answer is not supported by the context, clearly say that the information is not available in the regulation.
8. Do not add recommendations or external information.
9. Answer only what the student asked.
10. In tables with columns L, P/T, Total: each course row ends its title with three numbers. The credit hours are ALWAYS the third number. Example: "Course X 5 1 6" means 6 credit hours, not 5. Write each course on its own line as plain text, never as a table.
Regulation Context:
{context}

Student Question:
{question}

Answer:
"""

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            include_reasoning=False
        )

        answer = response.choices[0].message.content

        if answer and answer.strip():
            return answer.strip()

        return "No answer was generated."

    except Exception as error:
        print("Groq Error:", error)
        return "An error occurred while generating the answer."


if __name__ == "__main__":
    from backend.retriever import search_regulation

    question = input("Enter your question: ")
    chunks = search_regulation(question)
    answer = generate_answer(question, chunks)

    print("\nAssistant Answer:\n")
    print(answer)
