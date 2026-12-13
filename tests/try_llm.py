from pydantic import BaseModel
from resume_analyzer .llm import call_llm_json

class Ticket(BaseModel):
    name : str
    email: str
    issue: str

text = "Hello, my name is Govind. My phone screen has just blacked out. Email me at 1234@gmail.com"

res = call_llm_json(
    "Extract the customer's details from this support ticket.",
    text, Ticket,
)

print(res.name)
print(res.email)
print(res.issue)