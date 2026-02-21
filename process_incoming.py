import joblib
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import requests

def create_embedding(text_list):
    # https://github.com/ollama/ollama/blob/main/docs/api.md#generate-embeddings
    r = requests.post("http://localhost:11434/api/embed", json={
        "model": "bge-m3",
        "input": text_list
    })

    data = r.json()
    if "embeddings" not in data:
        print(f"Error: Unexpected API response: {data}")
        raise KeyError(f"'embeddings' not found in response. Got keys: {list(data.keys())}")
    return data["embeddings"]

def inference(prompt):
    r = requests.post("http://localhost:11434/api/generate", json={
        # "model": "deepseek-r1",
        # "model": "llama3.2",
        "model": "gemma3:12b",
        "prompt": prompt,
        "stream": False
    })

    response=r.json()

    return response["response"]


df=joblib.load("embedding.joblib")

incoming_query =input("ask a Question: ")
question_embedding=create_embedding([incoming_query])


#find similarity of question_embedding with other embeddings

# print(np.vstack(df['embedding'].values))
# print(np.vstack(df['embedding'].values).shape)

similarities=cosine_similarity(np.vstack(df['embedding']),question_embedding).flatten()
# print(similarities)
top_results=5
max_index = similarities.argsort()[::-1][0:top_results]
# print(max_index)
new_df =df.loc[max_index]
# print(new_df[["title","number","text"]])

prompt = f'''
I am teaching web development in my Sigma web development course.Here 
are videosubtitle chunks contaning video title,video number,start time in seconds,end time in seconds,the text at 
that time:   
{new_df[["title","number","text","start","end"]].to_json(orient="records")}
-------------------------------
"{incoming_query}"
User asked this question related to the video chunks,you have to answe where in human way(dont mention the above format,its just for you)where the content is taught and how much
content is taught (in which video and at what timestamp) and guide the user to go to that particular video.
If user asks unrelated question,tell him that you can only answer related questions to the course


'''
with open("prompt.txt","w") as f:
    f.write(prompt)

response=inference(prompt)
print(response)

with open("response.txt","w") as f:
    f.write(response)
# for index ,item in new_df.iterrows():
#     print(index,item["title"],item["number"],item["text"],item["start"],item["end"])

