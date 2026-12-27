
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI()

description = input("Describe your application: ")

print("Generating a response")

response = client.responses.create(
    model=os.environ["OPENAI_MODEL"],
    input=description
)

print(response.output_text)
print("Model:", response.model)
print("Total tokens:", response.usage.total_tokens)
