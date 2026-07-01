import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

load_dotenv()

openai_key = os.getenv("OPENAI_API_KEY")
print(f"Key starts with: {openai_key[:12] if openai_key else 'None'}... length {len(openai_key) if openai_key else 0}")

try:
    llm = ChatOpenAI(model="gpt-4o-mini", api_key=openai_key)
    res = llm.invoke([HumanMessage(content="Hello, respond with one word: 'ok'.")])
    print("Success! OpenAI API returned:", res.content)
except Exception as e:
    print("ERROR testing OpenAI API key:")
    import traceback
    traceback.print_exc()
