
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


def label_course_hours(text):
    """Name the three hour numbers in course table rows.

    Extracted PDF tables lose their column headers. Rows read either
    "L P/T Total" or, on some pages, "Total P/T L". Credit hours follow
    Total = L + P/T // 2 (courses with no credit have Total 0), which
    tells the two orders apart. Anything else is left unchanged.
    """
    words = text.split()

    def read(i):
        row = words[i:i + 3]
        if len(row) < 3 or not all(len(w) == 1 and w in "0123456789" for w in row):
            return None
        if i and words[i - 1].endswith(","):
            return None
        a, b, c = map(int, row)
        if b == 0 and c == 0 and a:
            return a, b, 0, True
        if b == 0 and a == 0 and c:
            return c, b, 0, False
        if a and c == a + b // 2:
            return a, b, c, True
        if c and a == c + b // 2:
            return c, b, a, False
        return None

    result = []
    i = 0
    while i < len(words):
        found = read(i)
        following = read(i + 1)
        if found and not (not found[3] and following and following[3]):
            lecture, practical, credit, _ = found
            result.append(
                f"(lecture hours: {lecture}, practical hours: {practical}, "
                f"credit hours: {credit})"
            )
            i += 3
        else:
            result.append(words[i])
            i += 1

    return " ".join(result)


def generate_answer(question, retrieved_chunks):

    if not retrieved_chunks:
        return "المعلومات المطلوبة غير موجودة في اللائحة."

    context = ""

    for chunk in retrieved_chunks:
        context += f"\nPage {chunk['page']}:\n{label_course_hours(chunk['text'])}\n"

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
10. For course hours, use exactly the labelled values such as "credit hours: N". Write each course on its own line as plain text, never as a table.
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
