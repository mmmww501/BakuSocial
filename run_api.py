# run_api.py
# Same as typing "uvicorn api:app --reload --host 0.0.0.0",
# but you can run it with PyCharm's Run button.
# Then open http://127.0.0.1:8000/docs

import uvicorn

# The guard stops macOS from starting the server twice when reload is on
if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
