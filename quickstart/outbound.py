import plivo
from dotenv import load_dotenv
import os


load_dotenv()

auth_id = os.environ.get("AUTH_ID")
auth_token = os.environ.get("AUTH_TOKEN")


client = plivo.RestClient(auth_id, auth_token)

response = client.calls.create(
    from_='+918031295494',  
    to_='+918884959047',  
    answer_url='https://s3.amazonaws.com/static.plivo.com/answer.xml',
    answer_method='GET'
)

print(response)