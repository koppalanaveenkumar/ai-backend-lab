"""
Retrieval-Augmented Generation

పదం	            అర్థం	                    Exam లో
Retrieval	సరైన chunks వెతకడం	          సరైన page తెరవడం
Augmented	వాటిని question తో కలపడం	   Page ని question పక్కన పెట్టడం
Generation	LLM answer రాయడం	        Student answer రాయడం


    Word                        అర్థం
Hallucination	    LLM లేని విషయాన్ని confident గా చెప్పడం
Grounded	        Answer మనం ఇచ్చిన chunks ఆధారంగా ఉండటం
Citation	        Answer ఎక్కడి నుండి వచ్చిందో చూపించడం
"""

from groq import Groq
from dotenv import load_dotenv

load_dotenv()

llm = Groq()

chunks = [
    "Order A-1042 was delivered on 5 December and paid by UPI.",
    "Refunds are issued for damaged items withing 7 days of delivery.",
]

context = ""
number = 1
# Loop ప్రతి chunk ముందు [1], [2] పెట్టి, అన్నీ ఒకే text గా కలుపుతుంది. ఇదే Augment.
for chunk in chunks:
    context = context + "[" + str(number) + "] " + chunk + "\n"
    number += 1

# Piece 2: LLM ని అడగడం
# Test 1
# rule = "Answer using only the context. If the answer is not there, say I don't know. Give the source number like [1]."
# Test 2
# rule = "Answer the question."
# Test 3
# rule = "Answer using only the context. Give the source number like [1] after each fact. If the answer is not there, say only: I don't know. Do not give a source number then."

# rule, today, prompt lines ని ఇలా మార్చు:
# Test 4
rule = "Answer using only the context and today's date. You may combine facts and compare dates to work out the answer. After each fact, give the number of the line where it is written, like [1]. Today's date has no number. If a fact you need is missing, say only: I don't know."
# Test 1
# question = "Do you deliver to Dubai?"
# Test 2
question = "Is order A-1042 eligible for money back?"

# today = "Today is 28 December."
today = "Today's date: 28 December"

# Test 1
# prompt = rule + "\n\nContent:\n" + context + "\nQuestion: " + question

# Test 2
# prompt = rule + "\n\nContent:\n" + context + today + "\nQuestion: " + question

prompt = rule + "\n\n" + today + "\n\nContext:\n" + context + "\nQuestion: " + question
print(prompt)
print("-----")
# rule, today, prompt lines ని ఇలా మార్చు:

reply = llm.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[{"role": "user", "content": prompt}],
    temperature=0,  # అంటే మోడల్ క్రియేటివ్‌గా ఊహించకుండా, ప్రతిసారీ దాదాపు ఒకే రకమైన, ఎక్కువ అవకాశం ఉన్న సమాధానం ఇచ్చేలా చేసే సెట్టింగ్.
    reasoning_effort="low",
    max_tokens=500,
)
# print("Answer:", reply.choices[0].message.content)
# Rule + chunks + question ఒకే prompt లో పంపుతున్నాం. ఇదే Generate.

answer = reply.choices[0].message.content
print("Answer:", answer)

number = 1
for chunk in chunks:
    if "[" + str(number) + "]" in answer:
        print("Source", number, ":", chunk)
    number += 1
