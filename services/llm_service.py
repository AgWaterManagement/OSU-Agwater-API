import os
import globals

import httpx
#import ollama
import chromadb
import json
import psycopg2



# Save the host name and port for the server that will be running the Ollama API and the ChromaDB vector database.
# OLLAMA_CHROMA_HOST = "10.162.32.132"  # The server host IP address. Hostname is actually eng-gilm122-02

# Set the variable for the default LLM model
DEFAULT_LLM = 'gemma3'
#OLLAMA_API_URL = "http://eng-gilm122-02/ollama/" # The Ollama API host URL. This is the URL of the Ollama API server hosted on eng-gilm122-02
OLLAMA_API_URL = "http://localhost:11434" # The Ollama API host URL. This is the URL of the Ollama API server hosted on this machine, eng-agwater
# OLLAMA_API_PORT = 11434

# SmartTap is already deployed as its own internal FastAPI service on this same machine
# (see SmartTap's deploy/README-SERVER.md). This is the base URL llm_chat_route() calls
# internally to fetch data/evidence for data and advisory questions.
SMARTTAP_API_URL = os.getenv("SMARTTAP_API_URL", "http://127.0.0.1:8000")


# ChromaDB configuration.
# IMPORTANT: When running the chroma run command to start the ChromaDB server, the local database path MUST be surrounded by double-quotes (i.e., "D:\\AgWater-RAG-LLM\\chroma_database")
# The full command to start the server is as follows:
# For a local database: chroma run --path "D:\\AgWater-RAG-LLM\\chroma_database" --port 8100
# For a remote database: chroma run --host <REMOTE-HOST> --port 8100
CHROMADB_PATH = "D:\\AgWater-RAG-LLM\\chroma_database"
#CHROMADB_HOST = "http://eng-gilm122-02/chroma"  # The host URL for the ChromaDB vector database. This is the URL of the ChromaDB server hosted on eng-gilm122-02
CHROMADB_HOST = "localhost"  # The host URL for the ChromaDB vector database. This is the URL of the ChromaDB server hosted on this machine, eng-agwater
CHROMADB_PORT = 8100
CHROMADB_COLLECTION_NAME = "encodings"


# def retrieve_relevant_chunks_old(query_string, top_n=3):
#     """
#     Retrieve the most relevant chunks from the Qdrant vector database
#     based on the query string.

#     Input:
#     - query_string (str): The query string to search for in the Qdrant vector database.
#     - top_n (int): The number of most relevant chunks to return. Default is 3.

#     Output:
#     - scored_points (list): A list of the most relevant chunks and their similarity scores.
#     """
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Called with query_string: {query_string}, top_n: {top_n}")

#     # Generate the embedding for the query string using Ollama's embedding model.
#     # ChromaDB automatically handles embedding generation, so we can use it directly.

#     # Open our ChromaDB vector database
#     #chroma_client = chromadb.PersistentClient(path=CHROMADB_PATH)
#     chroma_client = chromadb.HttpClient(host=CHROMADB_HOST, port=CHROMADB_PORT)  # Use the HTTP client to connect to ChromaDB. Preferred for production use
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Connected to ChromaDB at {CHROMADB_HOST}:{CHROMADB_PORT}")

#     chroma_collection = chroma_client.get_collection(name=CHROMADB_COLLECTION_NAME)
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Connected to ChromaDB collection {CHROMADB_COLLECTION_NAME}")

#     # Search the ChromaDB collection for the most relevant chunks
#     # ERROR: This is where the difficulty arises. The query is not returning any results.
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Querying ChromaDB collection {CHROMADB_COLLECTION_NAME} for the {top_n} most relevant chunks of information related to the user query '{query_string}'")
#     query_results = chroma_collection.query(
#         query_texts=[query_string],  # The query string to search for. Automatically encoded by ChromaDB
#         n_results=top_n,  # The number of most relevant chunks to return
#         include=["documents", "metadatas"]  # Include the documents and metadata in the results
#     )

#     # There is no output after this point.


#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Query successful! Query results: {query_results}")

#     qrd0 = query_results['documents'][0]
#     qrm0 = query_results['metadatas'][0]
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Query successful! Number of results: {len(qrd0)}")
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Query results: {qrd0[0]}")  # Log the first document returned
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: Query metadata: {qrm0}")  # Log the metadata for the first document returned

#     _qrd0 = list(qrd0)  # Convert the documents to a list
#     _qrm0 = list(qrm0)  # Convert the metadata to a list
    
#     scored_points = list(zip(_qrd0, _qrm0))
#     globals.llm_logger.info(f" - retrieve_relevant_chunks: scored_points is {scored_points}")

#     # With the scored_points gathered, we can now return those points to be
#     # used as context for the LLM. We will return the top_n most relevant chunks
#     # and their similarity scores.

#     return scored_points  # Return the scored points as a list of tuples (document, metadata)


def retrieve_relevant_chunks(query_string: str, top_n: int = 10) -> list[tuple[str, dict]]:
  """
  Retrieve the most relevant chunks from the ChromaDB vector database
  based on the query string.
  
  Input:
    - query_string (str): The query string to search for in the ChromaDB vector database.
    - top_n (int): The number of most relevant chunks to return. Default is 3.

  Output:
    - scored_points (list(tuple)): A list of the most relevant chunks and their related metadata (document(str), metadata(dict)).
  """

  # Generate the embedding for the query string using Ollama's embedding model.
  # ChromaDB automatically handles embedding generation, so we can use it directly.
  #query_embedding = await generate_embeddings(query_string)

  # Open our Qdrant vector database
  #qdrant_client = AsyncQdrantClient(path=collection_path)
  
  # Open our ChromaDB vector database (current implementation)
  #chroma_client = chromadb.PersistentClient(path=chromadb_path)
  chroma_client = chromadb.HttpClient(host=CHROMADB_HOST, port=CHROMADB_PORT)  # Use the ChromaDB HTTP client to connect to the serverer
  # Open the ChromaDB collection, or create it if it doesn't exist.
  # The collection name is "test_db" for testing purposes.
  # chroma_collection = chroma_client.get_or_create_collection(
  #   name=chromadb_collection_name,
  #   configuration={
  #     "hnsw": {
  #       "space": "cosine"  # Use cosine distance for similarity search
  #     }
  #   }
  # )
  globals.llm_logger.info(f"retrieve_relevant_chunks: Connection to ChromaDB established at host '{CHROMADB_HOST}:{CHROMADB_PORT}'.")
  chroma_collection = chroma_client.get_collection(name=CHROMADB_COLLECTION_NAME)
  globals.llm_logger.info(f"retrieve_relevant_chunks: ChromaDB collection '{CHROMADB_COLLECTION_NAME}' opened successfully.")

  # Search the Qdrant vector database for the most relevant chunks
  # We use the encoded query string to find the most similar chunks,
  # and we use the cosine similarity to rank them. The cosine similarity
  # is set in the Qdrant vector collection of "test" itself.
  # scored_points = await qdrant_client.query_points(
  #   collection_name=collection_name,
  #   query=query_embedding,
  #   limit=top_n,
  #   with_payload=True,  # We want to retrieve the payload (document_id and text) along with the points
  # )

  # Search the ChromaDB collection for the most relevant chunks
  globals.llm_logger.info(f"retrieve_relevant_chunks: Querying ChromaDB collection '{CHROMADB_COLLECTION_NAME}' for the {top_n} most relevant chunks of information related to the user query '{query_string}'")
  try:
    query_results = chroma_collection.query(
        query_texts=[query_string],  # The query string to search for
        n_results=top_n,  # The number of most relevant chunks to return
        include=["documents", "metadatas"]  # Include the documents and metadata in the results
    )
  except Exception as e:
    globals.llm_logger.error(f"retrieve_relevant_chunks: Error querying ChromaDB collection '{CHROMADB_COLLECTION_NAME}': {str(e)}")
    return []

  globals.llm_logger.info(f"retrieve_relevant_chunks: Retrieved {len(query_results['documents'][0])} relevant chunks from ChromaDB collection '{CHROMADB_COLLECTION_NAME}'.")
  # print(f"retrieve_relevant_chunks: Retrieved documents: {query_results['documents'][0]}")
  # print(f"retrieve_relevant_chunks: Retrieved metadata: {query_results['metadatas'][0]}")

  scored_points = list(zip(query_results['documents'][0], query_results['metadatas'][0]))


  # The scored_points will be a list of tuples (document, metadata) where
  # document is the text chunk and metadata is a dictionary containing
  # the document ID and other relevant information.
  for _, metadata in scored_points:
    # Print the retrieved document and its metadata
    #print(f"Text Chunk: {doc}\nSource File: {metadata['source_file']}\n")
    globals.llm_logger.info(f"Source File: {metadata['source_file']}")

  # With the scored_points gathered, we can now return those points to be
  # used as context for the LLM. We will return the top_n most relevant chunks
  # and their similarity scores.

  # Close the Qdrant client for this function
  # IMPORTANT: All asynronous Qdrant clients must be awaited and closed
  #await qdrant_client.close()
  # Finally, return the relevant chunks and their similarity scores
  #return scored_points.points

  # Close the ChromaDB client for this function
  #chroma_client.close()
  # Finally, return the relevant chunks and the filenames where they originated from
  return scored_points  # Return the scored points as a list of tuples (document, metadata)


# --- SmartTap integration -----------------------------------------------------------------
# SmartTap already runs as its own internal service (see SMARTTAP_API_URL above). These two
# helpers let llm_chat_route() decide whether a question needs SmartTap data, and fetch that
# data internally so the LLM answer comes back grounded in it, without changing the /llm/chat
# request or response contract that the frontend already uses.

SMARTTAP_QUESTION_TYPES = ("general", "data_request", "advisory")

SMARTTAP_CLASSIFIER_PROMPT = """You classify a question about Oregon agricultural water use into exactly one category.
Reply with only one word, lowercase, no punctuation: general, data_request, or advisory.

- general: a definitional or background question (e.g. "What is drip irrigation?").
- data_request: asks for a specific number, chart, or time series (e.g. "Show ET for Corvallis in July 2024").
- advisory: asks for a recommendation that depends on current or historical data (e.g. "Should I irrigate this week?").

Question: {query}
Category:"""


def classify_question_type(user_query, llm_model=DEFAULT_LLM):
    """
    Classify a question as 'general', 'data_request', or 'advisory' using the same
    Ollama model already used for chat. Defaults to 'general' (the existing RAG-only
    behavior) if classification fails for any reason, so a classifier outage never
    breaks the chat.
    """
    try:
        with httpx.Client(base_url=OLLAMA_API_URL) as client:
            response = client.post(
                '/api/chat',
                json={
                    'model': llm_model,
                    'messages': [
                        {'role': 'user', 'content': SMARTTAP_CLASSIFIER_PROMPT.format(query=user_query)},
                    ],
                    'stream': False,
                },
                timeout=30.0,
            )
        content = response.json()['message']['content'].strip().lower()
        for question_type in SMARTTAP_QUESTION_TYPES:
            if question_type in content:
                return question_type
    except Exception as e:
        globals.llm_logger.error(f"classify_question_type: classification failed, defaulting to 'general': {e}")
    return "general"


def fetch_smarttap_evidence(user_query):
    """
    Call SmartTap's already-deployed /api/query endpoint internally to retrieve
    data/evidence for a data_request or advisory question.

    Returns the parsed SmartTap response dict, or None if SmartTap could not be
    reached or returned an error (the caller falls back to a plain RAG answer).
    """
    try:
        with httpx.Client(base_url=SMARTTAP_API_URL, timeout=httpx.Timeout(300.0, connect=5.0)) as client:
            response = client.post('/api/query', json={'query': user_query})
            response.raise_for_status()
            return response.json()
    except Exception as e:
        globals.llm_logger.error(f"fetch_smarttap_evidence: SmartTap request failed: {e}")
        return None


def confirm_smarttap_evidence(pending_spec, original_query):
    """
    Call SmartTap's /api/confirmation/confirm to run a query the user has just
    confirmed (SmartTap only resolves the query into `pending_spec` before this;
    it does not fetch any data until confirmed). Same return contract as
    fetch_smarttap_evidence().
    """
    try:
        with httpx.Client(base_url=SMARTTAP_API_URL, timeout=httpx.Timeout(300.0, connect=5.0)) as client:
            response = client.post(
                '/api/confirmation/confirm',
                json={'pending_spec': pending_spec, 'original_query': original_query},
            )
            response.raise_for_status()
            return response.json()
    except Exception as e:
        globals.llm_logger.error(f"confirm_smarttap_evidence: SmartTap request failed: {e}")
        return None


def get_llm_output(parameters):
    """
    This function accepts a user query and uses it to query the Chroma database
    for any relevant information to provide context for the LLM model.
    
    It then uses the Ollama API to generate a response based on the query and
    the retrieved context.
    
    Args:
        user_query (str): The user's question to be processed by the LLM.
        chat_history (list[dict]): A list of previous messages in the chat history.
                                  This is optional and can be used to provide context for the LLM.
        llm_model (str): The name of the LLM model to use. Defaults to DEFAULT_LLM.
        
    Returns:
        str: A JSON string with the LLM's response and a list of referenced documents.
    """
    globals.llm_logger.info(f" - get_llm_output: Called with parameters: {parameters}")

    # Parse the parameters from the request
    user_query = parameters['user_query'].strip()  # Get the user query from the parameters and strip any leading/trailing whitespace
    if not user_query:
        return {"error": "User query cannot be empty"}, 400
    
    additional_data = parameters['additional_data']  # A dictionary of additional data to provide to the LLM for context. This can include recent or historic drought data, stream flow data, snowpack data, etc.
    
    chat_history_raw = parameters['chat_history']  # Assuming chat_history is a list of previous messages
    chat_history = []
    for msg in chat_history_raw:
        chat_history.append({"role": "user", "content": msg["question"]})
        chat_history.append({"role": "assistant", "content": msg["answer"]})

    llm_model = parameters['llm_model']  # if 'llm_model' in parameters else DEFAULT_LLM  # Use the specified LLM model or default to DEFAULT_LLM if not provided
    
    num_chunks = parameters['num_chunks']  # if 'num_chunks' in parameters else 5  # Use the specified number of chunks to retrieve from the vector database, default is 5

    globals.llm_logger.info(f" - get_llm_output: User query: {user_query}")
    globals.llm_logger.info(f" - get_llm_output: Chat history: {chat_history}")
    globals.llm_logger.info(f" - get_llm_output: LLM model: {llm_model}")

    #stream = parameters['stream']  # if 'stream' in parameters else False  # Whether to stream the response from the LLM, default is False
    # globals.llm_logger.info("get_llm_output: Retrieving relevant chunks for the user query. Calling retrieve_relevant_chunks()")
    # IMPORTANT: We are using a top_n of 6 to retrieve the most relevant chunks from the Chroma database.
    # This can be adjusted based on the use case and the amount of context needed for the LLM to generate a response.
    # HOWEVER, if we attempt to use too many context chunks, the LLM may not be able to process them all, or may not be able to reference the chat history either.
    # When top_n < 6, the LLM is not provided enough context to generate an informative response.
    context_chunks = retrieve_relevant_chunks(user_query, top_n=num_chunks)

    globals.llm_logger.info(f" - get_llm_output: Retrieved {len(context_chunks)} context chunks for the user query.")

    # context_chunks will be a list of tuples (text, metadata) where
    # text is the text chunk and metadata is a dictionary containing
    # the filename and other relevant information.
    # For example, context_chunks = [(text_chunk_1, {'source_file': 'file1.txt'}), (text_chunk_2, {'source_file': 'file2.txt'})]

    # Save the file name for each point in a set to use to generate our references
    referenced_documents = set()

    # Iterate through the retrieved context chunks and store the text and metadata
    # in a list of tuples (text, file_name).
    for _, metadata in context_chunks:
        # Store the text and file name in the list of context chunks
        # The metadata is a dictionary containing the document ID and other relevant information.
        referenced_documents.add(metadata['source_file'])
        #context_chunks.append((text, metadata['source_file']))


    # instruction_prompt = f'''You are a helpful chatbot that only answers questions related to agriculture and water management.
    # Use the previous conversation history and the following pieces of context to answer the question.
    # {'\n'.join([f' - {doc}' for doc, _ in context_chunks])}
    # '''

    # AgWater specific instruction prompt for the chatbot. Still needs further work
    #   to ensure that the chatbot only answers questions related to agriculture and water management.
    # Of course, such LLM restrictions and guardrails are the domain of many researchers and developers working on AI safety and alignment,
    #   so it should be understandable that this aspect of our tool is not perfect and may have limitations.
    additional_data_lines = '\n'.join([f' - {key}: {value}' for key, value in additional_data.items()])
    context_chunk_lines = '\n'.join([f' - {doc}' for doc, _ in context_chunks])
    instruction_prompt = f'''You are a helpful chatbot that only answers questions related to agriculture, water management and drought management.
    Use the previous conversation history and the following pieces of context to answer the question. If the answer is not in the context, state that the answer is not available.
    Don't make up any new information and strictly only rely on the sources provided and the chat history:
    {additional_data_lines}
    {context_chunk_lines}
    '''


    globals.llm_logger.info(f"after setting instruction prompt - user_query={user_query}, llm_model={llm_model}")

    ollama_messages = chat_history + [
        {'role': 'system', 'content': instruction_prompt},
        {'role': 'user', 'content': user_query}
    ]


    # Use the Ollama API to chat with the chatbot
    # response = ollama.chat(
    #     model = llm_model,  # Use the specified LLM model
    #     # messages = chat_history + [
    #     #     {'role': 'system', 'content': instruction_prompt},
    #     #     {'role': 'user', 'content': user_query},
    #     # ],
    #     messages = ollama_messages,
    #     stream = False,  # Set to True for streaming response
    # )
    with httpx.Client(base_url=OLLAMA_API_URL) as client:
        response_data = client.post(
            '/api/chat',
            json={
                'model': llm_model,
                'messages': ollama_messages,
                'stream': False,
            },
            timeout=None,
        )

    response = response_data.json()

    # globals.llm_logger.info(f" - get_llm_output: Response from Ollama API: {response}")

    # # Check if the response contains an error
    # if 'error' in response:
    #     globals.llm_logger.error(f" - get_llm_output: Error from Ollama API: {response['error']}")
    #     return {"error": response['error']}, 500

    rds = list(referenced_documents)
    rts, _ = get_titles_from_filenames(rds)  # Get the titles for the referenced documents

    # Check if the response is being streamed or not. If it is being streamed, we need to handle the resulting ChatResponse Generator object
    # if stream:
    #     # If the response is being streamed, we need to handle the ChatResponse Generator object
    #     # and return the responses as they are generated.
    #     for chunk in response:
    #         # globals.llm_logger.info(f" - get_llm_output: Streaming response chunk: {chunk['message']['content']}")
    #         # This implementation does retrieve each chunk of the response as it is generated,
    #         # Return the chunk as a JSON string with the chat response and referenced documents
    #         yield json.dumps({"llm_response": chunk['message']['content'], "done": False})
    #         #yield chunk['message']['content']

    #     globals.llm_logger.info(f" - get_llm_output: returning references for the documents: {rds}")
    #     yield json.dumps({"done": True, "referenced_documents": rds, "referenced_titles": rts})  # Indicate that the streaming is done

    # else:   # If the response is not being streamed, we can return the final response directly
    #globals.llm_logger.info(f" - get_llm_output: Final response: {response['message']['content']}, referenced_documents: {rds}, referenced_titles: {rts}")
    return json.dumps({"content_type": "llm_response", "llm_response": response['message']['content'], "referenced_documents": rds, 'referenced_titles': rts})



def get_llm_output_stream(parameters):
    """
    This function accepts a user query and uses it to query the Chroma database
    for any relevant information to provide context for the LLM model.
    
    It then uses the Ollama API to generate a response based on the query and
    the retrieved context.
    
    Args:
        user_query (str): The user's question to be processed by the LLM.
        chat_history (list[dict]): A list of previous messages in the chat history.
                                  This is optional and can be used to provide context for the LLM.
        llm_model (str): The name of the LLM model to use. Defaults to DEFAULT_LLM.
        
    Returns:
        str: A JSON string with the LLM's response and a list of referenced documents.
    """
    
    globals.llm_logger.info(f" - get_llm_output_stream: Called with parameters: {parameters}")

    # Parse the parameters from the request
    user_query = parameters['user_query'].strip()  # Get the user query from the parameters and strip any leading/trailing whitespace
    if not user_query:
        return {"error": "User query cannot be empty"}, 400
    
    additional_data = parameters['additional_data']  # A dictionary of additional data to provide to the LLM for context. This can include recent or historic drought data, stream flow data, snowpack data, etc.

    
    chat_history_raw = parameters['chat_history']  # Assuming chat_history is a list of previous messages each stored as a dictionary with "question" and "answer" keys
    # IMPORTANT: In order for the LLM to be able to use the chat history, it must be a list of dictionaries that contains the "role" and "content" keys for both
    # user and assistant messages. If the chat history is not in this format, it will not work correctly.
    # {"question": "What is drip irrigation?", "answer": "Drip irrigation is a method of irrigation..."} -> {"role": "user", "content": "What is drip irrigation?"}, {"role": "assistant", "content": "Drip irrigation is a method of irrigation..."}
    chat_history = []
    for msg in chat_history_raw:
        chat_history.append({"role": "user", "content": msg["question"]})
        chat_history.append({"role": "assistant", "content": msg["answer"]})

    llm_model = parameters['llm_model']  # if 'llm_model' in parameters else DEFAULT_LLM  # Use the specified LLM model or default to DEFAULT_LLM if not provided
    
    num_chunks = parameters['num_chunks']  # if 'num_chunks' in parameters else 5  # Use the specified number of chunks to retrieve from the vector database, default is 5

    # globals.llm_logger.info("get_llm_output: Retrieving relevant chunks for the user query. Calling retrieve_relevant_chunks()")
    # IMPORTANT: We are using a top_n of 3 to retrieve the most relevant chunks from the Chroma database.
    # This can be adjusted based on the use case and the amount of context needed for the LLM to generate a response.
    # HOWEVER, if we attempt to use too many context chunks, the LLM may not be able to process them all, or may not be able to reference the chat history either.
    context_chunks = retrieve_relevant_chunks(user_query, top_n=num_chunks)

    globals.llm_logger.info(f" - get_llm_output_stream: Retrieved {len(context_chunks)} context chunks for the user query.")

    # context_chunks will be a list of tuples (text, metadata) where
    # text is the text chunk and metadata is a dictionary containing
    # the filename and other relevant information.
    # For example, context_chunks = [(text_chunk_1, {'source_file': 'file1.txt'}), (text_chunk_2, {'source_file': 'file2.txt'})]

    # Save the file name for each point in a set to use to generate our references
    referenced_documents = set()

    # Iterate through the retrieved context chunks and store the text and metadata
    # in a list of tuples (text, file_name).
    for _, metadata in context_chunks:
        # Store the text and file name in the list of context chunks
        # The metadata is a dictionary containing the document ID and other relevant information.
        referenced_documents.add(metadata['source_file'])
        #context_chunks.append((text, metadata['source_file']))

    # instruction_prompt = f'''You are a helpful chatbot that only answers questions related to agriculture and water management.
    # Use the previous conversation history and the following pieces of context to answer the question.
    # {'\n'.join([f' - {doc}' for doc, _ in context_chunks])}
    # '''

    # AgWater specific instruction prompt for the chatbot. Still needs further work
    # to ensure that the chatbot only answers questions related to agriculture and water management.
    additional_data_lines = '\n'.join([f' - {key}: {value}' for key, value in additional_data.items()])
    context_chunk_lines = '\n'.join([f' - {doc}' for doc, _ in context_chunks])
    instruction_prompt = f'''You are a helpful chatbot that only answers questions related to agriculture, water management, and drought management.
    Use only the previous conversation history and the following pieces of context to answer the question. If the answer is not in the context, state that the answer is not available.
    Don't make up any new information and strictly only rely on the sources provided and the chat history:
    {additional_data_lines}
    {context_chunk_lines}
    '''


    #globals.llm_logger.info(f"after setting instruction prompt - user_query={user_query}, llm_model={llm_model}, stream={stream}")

    ollama_messages = chat_history + [
        {'role': 'system', 'content': instruction_prompt},
        {'role': 'user', 'content': user_query}
    ]


    # Use the Ollama API to chat with the chatbot
    # response = ollama.chat(
    #     model = llm_model,  # Use the specified LLM model
    #     # messages = chat_history + [
    #     #     {'role': 'system', 'content': instruction_prompt},
    #     #     {'role': 'user', 'content': user_query},
    #     # ],
    #     messages = ollama_messages,
    #     stream = True,  # Set to True for streaming response
    # )

    rds = list(referenced_documents)
    rts, _ = get_titles_from_filenames(rds)  # Get the titles for the referenced documents


    globals.llm_logger.info(f" - get_llm_output_stream: Retrieved {len(rds)} referenced documents: {rds}")
    globals.llm_logger.info(f" - get_llm_output_stream: Retrieved {len(rts)} referenced titles: {rts}")

    try:
        with httpx.Client(base_url=OLLAMA_API_URL) as client:
            with client.stream(
                'POST',
                '/api/chat',
                json={
                    'model': llm_model,
                    'messages': ollama_messages,
                    'stream': True,    
                },
                timeout=None,
            ) as response_data:
                globals.llm_logger.info(f" - get_llm_output_stream: Received response from Ollama API with status code {response_data.status_code}")
                for line in response_data.iter_lines():
                    if line.strip():  # Check if the line is not empty
                        json_line = json.loads(line)  # Parse the JSON line
                        yield json.dumps({"content_type": "llm_response", "llm_response": json_line['message']['content'], "done": False}) + "\n"


        # After the streaming is done, we can return the referenced documents and titles as a final message to indicate that the streaming is complete and provide the references for the response.
        yield json.dumps({"content_type": "document_info", "referenced_documents": rds, "referenced_titles": rts}) + "\n"  # Indicate that the streaming is done

    except Exception as e:
        globals.llm_logger.error(f" - get_llm_output_stream_without_RAG: Error querying the LLM model: {e}")
        yield json.dumps({"error": str(e)}) + "\n", 500
        #return {"error": str(e)}, 500



def get_llm_output_without_RAG(parameters):
    """
    This function accepts a user query and uses it to query the Chroma database
    for any relevant information. However, this information is NOT provided as context
    to the LLM model. Instead, it simply uses the user query to generate a response
    from the LLM model without any additional context.
    
    THIS FUNCTION IS INTENDED FOR TESTING PURPOSES ONLY AND SHOULD NOT BE USED IN PRODUCTION.
    
    Args:
        user_query (str): The user's question to be processed by the LLM.
        llm_model (str): The name of the LLM model to use. Defaults to DEFAULT_LLM.
        
    Returns:
        str: A JSON string with the LLM's response and a list of the documents most relevant to the user's query.
    """
    
    # Parse the parameters from the request
    user_query = parameters['user_query'].strip()  # Get the user query from the parameters and strip any leading/trailing whitespace
    if not user_query:
        return {"error": "User query cannot be empty"}, 400
    
    additional_data = parameters['additional_data']  # A dictionary of additional data to provide to the LLM for context. This can include recent or historic drought data, stream flow data, snowpack data, etc.
    
    #chat_history = parameters['chat_history']  # Assuming chat_history is a list of previous messages
    
    llm_model = parameters['llm_model']  # if 'llm_model' in parameters else DEFAULT_LLM  # Use the specified LLM model or default to DEFAULT_LLM if not provided

    num_chunks = parameters['num_chunks']  # if 'num_chunks' in parameters else 5  # Use the specified number of chunks to retrieve from the vector database, default is 5

    chat_history_raw = parameters['chat_history']  # Assuming chat_history is a list of previous messages each stored as a dictionary with "question" and "answer" keys
    # IMPORTANT: In order for the LLM to be able to use the chat history, it must be a list of dictionaries that contains the "role" and "content" keys for both
    # user and assistant messages. If the chat history is not in this format, it will not work correctly.
    chat_history = []
    for msg in chat_history_raw:
        chat_history.append({"role": "user", "content": msg["question"]})
        chat_history.append({"role": "assistant", "content": msg["answer"]})

    #stream = parameters['stream']  # if 'stream' in parameters else False  # Whether to stream the response from the LLM, default is False

    # globals.llm_logger.info("get_llm_output: Retrieving relevant chunks for the user query. Calling retrieve_relevant_chunks()")
    context_chunks = retrieve_relevant_chunks(user_query, top_n=num_chunks)

    # context_chunks will be a list of tuples (text, metadata) where
    # text is the text chunk and metadata is a dictionary containing
    # the filename and other relevant information.
    # For example, context_chunks = [(text_chunk_1, {'source_file': 'file1.txt'}), (text_chunk_2, {'source_file': 'file2.txt'})]

    # Save the file name for each point in a set to use to generate our references
    referenced_documents = set()

    # Iterate through the retrieved context chunks and store the text and metadata
    # in a list of tuples (text, file_name).
    for _, metadata in context_chunks:
        # Store the text and file name in the list of context chunks
        # The metadata is a dictionary containing the document ID and other relevant information.
        referenced_documents.add(metadata['source_file'])
        #context_chunks.append((text, metadata['source_file']))


    # AgWater specific instruction prompt for the chatbot. Still needs further work
    # to ensure that the chatbot only answers questions related to agriculture and water management.
    instruction_prompt = "You are a helpful chatbot that only answers questions related to agriculture, water management, and drought management."
    if additional_data:
        instruction_prompt += "\nHere is some additional data you can use to provide context:\n"
        instruction_prompt += '\n'.join([f' - {key}: {value}' for key, value in additional_data.items()])
    #globals.llm_logger.info(f"after setting instruction prompt - user_query={user_query}, llm_model={llm_model}, stream={stream}")

    ollama_messages = chat_history + [
        {'role': 'system', 'content': instruction_prompt},
        {'role': 'user', 'content': user_query},
    ]

    # Use the Ollama API to chat with the chatbot
    # response = ollama.chat(
    #     model = llm_model,  # Use the specified LLM model
    #     # messages = chat_history + [
    #     #     {'role': 'system', 'content': instruction_prompt},
    #     #     {'role': 'user', 'content': user_query},
    #     # ],
    #     messages = ollama_messages,
    #     stream = False,  # Set to True for streaming response
    # )
    with httpx.Client(base_url=OLLAMA_API_URL) as client:
        response_data = client.post(
            '/api/chat',
            json={
                'model': llm_model,
                'messages': ollama_messages,
                'stream': False,
            },
            timeout=None,
        )

    response = response_data.json()

    #
    rds = list(referenced_documents)
    rts, _ = get_titles_from_filenames(rds)  # Get the titles for the referenced documents

    # If the response is not being streamed, we can return the final response directly
    #globals.llm_logger.info(f" - get_llm_output: Final response: {response['message']['content']}")
    return json.dumps({"content_type": "llm_response", "llm_response": response['message']['content'], "referenced_documents": rds, 'referenced_titles': rts})



def get_llm_output_stream_without_RAG(parameters):
    """
    This function accepts a user query and uses it to query the Chroma database
    for any relevant information. However, this information is NOT provided as context
    to the LLM model. Instead, it simply uses the user query to generate a response
    from the LLM model without any additional context.
    
    THIS FUNCTION IS INTENDED FOR TESTING PURPOSES ONLY AND SHOULD NOT BE USED IN PRODUCTION.
    
    Args:
        user_query (str): The user's question to be processed by the LLM.
        llm_model (str): The name of the LLM model to use. Defaults to DEFAULT_LLM.
        
    Returns:
        str: A JSON string with the LLM's response and a list of the documents most relevant to the user's query.
    """
    
    # Parse the parameters from the request
    user_query = parameters['user_query'].strip()  # Get the user query from the parameters and strip any leading/trailing whitespace
    if not user_query:
        return {"error": "User query cannot be empty"}, 400
    
    additional_data = parameters['additional_data']  # A dictionary of additional data to provide to the LLM for context. This can include recent or historic drought data, stream flow data, snowpack data, etc.
    
    #chat_history = parameters['chat_history']  # Assuming chat_history is a list of previous messages
    
    llm_model = parameters['llm_model']  # if 'llm_model' in parameters else DEFAULT_LLM  # Use the specified LLM model or default to DEFAULT_LLM if not provided

    num_chunks = parameters['num_chunks']  # if 'num_chunks' in parameters else 5  # Use the specified number of chunks to retrieve from the vector database, default is 5

    chat_history_raw = parameters['chat_history']  # Assuming chat_history is a list of previous messages each stored as a dictionary with "question" and "answer" keys
    # IMPORTANT: In order for the LLM to be able to use the chat history, it must be a list of dictionaries that contains the "role" and "content" keys for both
    # user and assistant messages. If the chat history is not in this format, it will not work correctly.
    chat_history = []
    for msg in chat_history_raw:
        chat_history.append({"role": "user", "content": msg["question"]})
        chat_history.append({"role": "assistant", "content": msg["answer"]})

    #stream = parameters['stream']  # if 'stream' in parameters else False  # Whether to stream the response from the LLM, default is False

    # globals.llm_logger.info("get_llm_output: Retrieving relevant chunks for the user query. Calling retrieve_relevant_chunks()")
    context_chunks = retrieve_relevant_chunks(user_query, top_n=num_chunks)

    # context_chunks will be a list of tuples (text, metadata) where
    # text is the text chunk and metadata is a dictionary containing
    # the filename and other relevant information.
    # For example, context_chunks = [(text_chunk_1, {'source_file': 'file1.txt'}), (text_chunk_2, {'source_file': 'file2.txt'})]

    # Save the file name for each point in a set to use to generate our references
    referenced_documents = set()

    # Iterate through the retrieved context chunks and store the text and metadata
    # in a list of tuples (text, file_name).
    for _, metadata in context_chunks:
        # Store the text and file name in the list of context chunks
        # The metadata is a dictionary containing the document ID and other relevant information.
        referenced_documents.add(metadata['source_file'])
        #context_chunks.append((text, metadata['source_file']))

    instruction_prompt = "You are a helpful chatbot that only answers questions related to agriculture, water management, and drought management."
    if additional_data:
        instruction_prompt += "\nHere is some additional data you can use to provide context:\n"
        instruction_prompt += '\n'.join([f' - {key}: {value}' for key, value in additional_data.items()])


    # AgWater specific instruction prompt for the chatbot. Still needs further work
    # to ensure that the chatbot only answers questions related to agriculture and water management.
    # instruction_prompt = f'''You are a helpful chatbot that only answers questions related to agriculture and water management.
    # Use only the previous conversation history and the following pieces of context to answer the question. If the answer is not in the context, state that the answer is not available.
    # Don't make up any new information and strictly only rely on the sources provided and the chat history:
    # {'\n'.join([f' - {doc}' for doc, _ in context_chunks])}
    # '''


    #globals.llm_logger.info(f"after setting instruction prompt - user_query={user_query}, llm_model={llm_model}, stream={stream}")

    ollama_messages = chat_history + [
        {'role': 'system', 'content': instruction_prompt},
        {'role': 'user', 'content': user_query},
    ]

    #
    rds = list(referenced_documents)
    rts, _ = get_titles_from_filenames(rds)  # Get the titles for the referenced documents

    # If the response is being streamed, we need to handle the ChatResponse Generator object
    # and return the responses as they are generated.

    # Use the Ollama API to chat with the chatbot
    # response = ollama.chat(
    #     model = llm_model,  # Use the specified LLM model
    #     # messages = chat_history + [
    #     #     {'role': 'system', 'content': instruction_prompt},
    #     #     {'role': 'user', 'content': user_query},
    #     # ],
    #     messages = ollama_messages,
    #     stream = True,  # Set to True for streaming response
    # )

    try:
        with httpx.Client(base_url=OLLAMA_API_URL) as client:
            with client.stream(
                'POST',
                '/api/chat',
                json={
                    'model': llm_model,
                    'messages': ollama_messages,
                    'stream': True,    
                },
                timeout=None,
            ) as response_data:
                globals.llm_logger.info(f" - get_llm_output_stream_without_RAG: Received response from Ollama API with status code {response_data.status_code}")
                for line in response_data.iter_lines():
                    if line.strip():  # Check if the line is not empty
                        json_line = json.loads(line)  # Parse the JSON line
                        yield json.dumps({"content_type": "llm_response", "llm_response": json_line['message']['content'], "done": json_line['done']}) + "\n"


        yield json.dumps({"content_type": "document_info", "referenced_documents": rds, "referenced_titles": rts}) + "\n"  # Indicate that the streaming is done

    except Exception as e:
        globals.llm_logger.error(f" - get_llm_output_stream_without_RAG: Error querying the LLM model: {e}")
        yield json.dumps({"error": str(e)}) + "\n", 500
        #return {"error": str(e)}, 500

# This function retrieves the list of LLM models available in Ollama.
def get_llm_models():
    """
    This helper function retrieves the list of LLM models available in Ollama.
    
    Returns:
        models (list[dict]): A list of models available in Ollama, including
                                their names and their parameter sizes.
    """
    # ollama_models = ollama.list()['models']
    # model_list = []
    # for model in ollama_models:
    #     model_list.append(
    #         # {
    #         #     "name": model['model'],
    #         #     "parameter_size": model['details']['parameter_size']
    #         # }
    #         model['model'].split(':')[0]  # Extract the model name before any version tag
    #     )

    # #return ['ollama']
    # return model_list
    
    # Retrieve the list of LLM models currently available in Ollama on the eng-gilm122-02 computer.
    with httpx.Client(base_url=OLLAMA_API_URL) as client:
        response = client.get('/api/tags')
        response_data = response.json()
        return [model['name'] for model in response_data['models']]


# DEBUGGING: This function is used to test the LLM service by sending a test query to the LLM model
# and returning the response. It is currently commented out to avoid cluttering the API with unused endpoints.
# Uncomment it if you want to test the LLM service directly.

def test_llm(parameters):
    """
    This function tests the LLM service by sending a test query to the LLM model
    and returning the response. 
    
    Returns:
        str: A string containing the response from the LLM model.
    """
    globals.llm_logger.info(f" - test_llm: Querying the LLM model with the following parameters: {parameters}")

    user_query = parameters['user_query'].strip()  # Get the test query string from the parameters
    if not user_query:
        return {"error": "User query cannot be empty"}, 400
    
    model_name = parameters['llm_model'] if 'llm_model' in parameters else DEFAULT_LLM  # Use the specified LLM model or default to DEFAULT_LLM if not provided

    # Parse the provided chat history if it exists and convert it to a list of dictionaries
    # with "role" and "content" keys:

    chat_history_raw = parameters['chat_history']
    chat_history = []

    for msg in chat_history_raw:
        chat_history.append({"role": "user", "content": msg["question"]})
        chat_history.append({"role": "assistant", "content": msg["answer"]})

    ollama_messages = chat_history + [
        {'role': 'system', 'content': "You are a helpful assistant."},
        {'role': 'user', 'content': user_query}
    ]

    globals.llm_logger.info(f" - test_llm: Chat history: {chat_history}")

    globals.llm_logger.info(f" - test_llm: User query: {user_query}")



    try:
        # response = ollama.chat(
        #     model=DEFAULT_LLM,  # Use the default LLM model
        #     messages=chat_history + [
        #         {'role': 'system', 'content': 'You are a helpful assistant.'},
        #         {'role': 'user', 'content': query_string},
        #     ],
        #     stream=False,  # Set to True for streaming response
        # )
        with httpx.Client(base_url=OLLAMA_API_URL) as client:
            response = client.post(
                '/api/chat',
                json={
                    'model': model_name,
                    'messages': ollama_messages,
                    'stream': False
                },
                timeout=None,
            )

        response_data = response.json()

        rds = [ "doc_1.txt", "doc_2.pdf"]  # No context chunks are retrieved in this test function
        rts = [ "Document 1", "Document 2"]  # No titles are retrieved in this test function

        globals.llm_logger.info(f" - test_llm: Final response: {response_data['message']['content']}, referenced_documents: {rds}, referenced_titles: {rts}")
        return json.dumps({"content_type": "llm_response", "llm_response": response_data['message']['content'], "referenced_documents": rds, "referenced_titles": rts})
        #return response['message']['content']
    
    except Exception as e:
        globals.llm_logger.error(f" - test_llm: Error querying the LLM model: {e}")
        return json.dumps({"error": str(e)}), 500
        #return {"error": str(e)}, 500
    
    # If the response is being streamed, we need to handle the ChatResponse Generator object
    # if stream:
    #     for chunk in response:
    #         #globals.llm_logger.info(f" - test_llm: Streaming response chunk: {chunk['message']['content']}")
    #         yield chunk['message']['content']
    #         #yield json.dumps({"llm_response": chunk['message']['content'], "referenced_documents": ["document 1", "document 2", "document 3"]})
    # else:
    #     #return json.dumps({"llm_response": response['message']['content'], "referenced_documents": ["document 1", "document 2", "document 3"]})
    #     yield "done"


def test_llm_streaming(parameters):
    """
    This function tests the LLM service by sending a test query to the LLM model
    and returning the response in a streaming manner.

    Args:
        parameters (dict): A dictionary containing the parameters for the LLM query.
                           It should contain 'user_query' as a key.

    Yields:
        str: A string containing the response from the LLM model, chunk by chunk.
    """
    globals.llm_logger.info(f" - test_llm_streaming: Querying the LLM model with the following parameters: {parameters}")

    query_string = parameters['user_query'].strip()  # Get the test query string from the parameters
    if not query_string:
        yield json.dumps({"error": "Query string cannot be empty"}), 400

    model_name = parameters['llm_model'] if 'llm_model' in parameters else DEFAULT_LLM  # Use the specified LLM model or default to DEFAULT_LLM if not provided


    # Parse the provided chat history if it exists and convert it to a list of dictionaries
    # with "role" and "content" keys:

    chat_history_raw = parameters['chat_history']
    chat_history = []

    for msg in chat_history_raw:
        chat_history.append({"role": "user", "content": msg["question"]})
        chat_history.append({"role": "assistant", "content": msg["answer"]})

    ollama_messages = chat_history + [
        {'role': 'system', 'content': "You are a helpful assistant."},
        {'role': 'user', 'content': query_string}
    ]


    try:
        globals.llm_logger.info(f" - test_llm_streaming: Sending request to Ollama API with model: {model_name} and messages: {ollama_messages}")

        yield json.dumps({"done": False, "references": ["These", "are", "other", "referenced", "documents"]}) + "\n"

        # Use client.stream() so httpx reads lines incrementally as Ollama sends them,
        # rather than buffering the entire response before returning.
        with httpx.Client(base_url=OLLAMA_API_URL) as client:
            with client.stream(
                'POST',
                '/api/chat',
                json={
                    'model': model_name,
                    'messages': ollama_messages,
                    'stream': True,
                },
                timeout=None,
            ) as response:
                globals.llm_logger.info(" - test_llm_streaming: Receiving streaming response from Ollama API")
                for line in response.iter_lines():
                    if line.strip():
                        json_line = json.loads(line)
                        yield json.dumps({"llm_response": json_line['message']['content'], "done": json_line['done']}) + "\n"

    except Exception as e:
        globals.llm_logger.error(f" - test_llm_streaming: Error querying the LLM model: {e}")
        yield json.dumps({"error": str(e)}) + "\n"



# def generator_test(limit):
#     # Simulate a generator function that yields chunks of data
#     yield f"Starting generator with limit: {limit}\n"

#     # Simulate generating 10 chunks of data
#     for i in range(limit):  # Generate 10 chunks
#         yield f"Chunk {i + 1}\n"

#     yield "Generator completed.\n"


def put_llm_source(title, file, tags):
    """
    Inserts a new LLM source record into the PostgreSQL database.

    Args:
        title (str): The title of the source.
        file (File): The source filenames (e.g., URL or file path).
        tags (list): A list of tags associated with the source.

    Returns:
        dict: Result of the operation.
    """
    UPLOAD_FOLDER='D:\\AgWaterLLM\\uploads'

    if file.content_type != 'application/pdf':
        return json.dumps({"success": False, "message": "Only PDF files are allowed"}), 400

    # Save the PDF file
    filename = file.filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)

    # PostgreSQL connection parameters
    db_config = {
        'host': 'localhost',
        'database': 'agwater',
        'user': 'agwater',
        'password': '*agwater!',
        'port': 5433
    }

    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        # Create table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS llm_sources (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                filename TEXT NOT NULL,
                tags TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Insert the record
        cursor.execute("""
            INSERT INTO llm_sources (title, filename, tags)
            VALUES (%s, %s, %s)
        """, (title, filename, ','.join(tags)))
        
        conn.commit()
        file.save(filepath)
        globals.llm_logger.info(f"Successful LLM Source Submission: Title: {title}, Tags: {tags}, File: {filename}")

    except psycopg2.Error as e:
        globals.llm_logger.error(f"PostgreSQL Error inserting LLM source: {e}")
        if conn:
            conn.rollback()
        return json.dumps({"success": False, "message": str(e)}), 500
    
    except Exception as e:
        globals.llm_logger.error(f"Error inserting LLM source: {e}")
        if conn:
            conn.rollback()
        return json.dumps({"success": False, "message": str(e)}), 500
    
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        
    return json.dumps({'success': True, 'message': 'Source submission successful'}), 200



def put_llm_source2(title, file, tags):
    """
    Inserts a new LLM source record into the PostgreSQL database.

    Args:
        title (str): The title of the source.
        file (File): The source filenames (e.g., URL or file path).
        tags (list): A list of tags associated with the source.

    Returns:
        dict: Result of the operation.
    """
    UPLOAD_FOLDER='D:\\AgWaterLLM\\uploads'

    if file.content_type != 'application/pdf':
        return json.dumps({"success": False, "message": "Only PDF files are allowed"}), 400

    # Save the PDF file
    filename = file.filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)

    # PostgreSQL connection parameters
    db_config = {
        'host': 'localhost',
        'database': 'agwater',
        'user': 'agwater',
        'password': '*agwater!',
        'port': 5433
    }

    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        # Create table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS llm_sources (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                filename TEXT NOT NULL,
                tags TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Insert the record
        cursor.execute("""
            INSERT INTO llm_sources (title, filename, tags)
            VALUES (%s, %s, %s)
        """, (title, filename, ','.join(tags)))
        
        conn.commit()
        file.save(filepath)
        globals.llm_logger.info(f"Successful LLM Source Submission: Title: {title}, Tags: {tags}, File: {filename}")

    except psycopg2.Error as e:
        globals.llm_logger.error(f"PostgreSQL Error inserting LLM source: {e}")
        if conn:
            conn.rollback()
        return json.dumps({"success": False, "message": str(e)}), 500
    
    except Exception as e:
        globals.llm_logger.error(f"Error inserting LLM source: {e}")
        if conn:
            conn.rollback()
        return json.dumps({"success": False, "message": str(e)}), 500
    
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        
    return json.dumps({'success': True, 'message': 'Source submission successful'}), 200



def get_titles_from_filenames(filenames):
    """
    Query the PostgreSQL database for given filenames and return the corresponding titles.

    Args:
        filenames (list): A list of filename strings to search for.

    Returns:
        tuple: (titles list, status message)
    """
    # PostgreSQL connection parameters
    db_config = {
        'host': 'localhost',
        'database': 'agwater',
        'user': 'agwater',
        'password': '*agwater!',
        'port': 5433
    }
    
    titles = []
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        for filename in filenames:
            cursor.execute("SELECT title FROM llm_sources WHERE filename = %s", (filename,))
            row = cursor.fetchone()
            if row is not None and row[0] is not None:
                titles.append(row[0])
            else:
                titles.append(None)  # Append None if title not found for this filename
                
    except psycopg2.Error as e:
        return None, str(e)
    except Exception as e:
        return None, str(e)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    return titles, "success"



def put_llm_rating(question, answer, rating, model, comment, submitted_by):
    """
    Inserts a new LLM rating record into the PostgreSQL database or replaces an existing one.
    Uses PostgreSQL "INSERT ... ON CONFLICT" to handle both insert and update operations.

    Args:
        question (str): The question asked by the user.
        answer (str): The answer provided by the LLM.
        rating (int): The rating given by the user (1-5).
        model (str): The model used for the rating.
        comment (str): Optional comment from the user.
        submitted_by (str): User who submitted the rating.

    Returns:
        dict: Result of the operation.
    """
    globals.llm_logger.info(f"put_llm_rating called: {question}, {rating}, {model}, {comment}, {submitted_by}")
    
    # PostgreSQL connection parameters
    db_config = {
        'host': 'localhost',
        'database': 'agwater',
        'user': 'agwater',
        'password': '*agwater!',
        'port': 5433
    }
    
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        # Create table if it doesn't exist with unique constraint
        # cursor.execute("""
        #     CREATE TABLE IF NOT EXISTS llm_ratings (
        #         id SERIAL PRIMARY KEY,
        #         question TEXT NOT NULL,
        #         answer TEXT NOT NULL,
        #         rating INTEGER NOT NULL,
        #         model TEXT NOT NULL,
        #         comment TEXT,
        #         submitted_by TEXT,
        #         created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        #         updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        #         UNIQUE(question, answer, model)
        #     )
        # """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS llm_ratings (
                id SERIAL PRIMARY KEY,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                rating INTEGER NOT NULL,
                model TEXT NOT NULL,
                comment TEXT,
                submitted_by TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


        # Use INSERT ON CONFLICT to handle both insert and update
        # cursor.execute("""
        #     INSERT INTO llm_ratings (question, answer, rating, model, comment, submitted_by, updated_at)
        #     VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        #     ON CONFLICT (question, answer, model)
        #     DO UPDATE SET
        #         rating = EXCLUDED.rating,
        #         comment = EXCLUDED.comment,
        #         submitted_by = EXCLUDED.submitted_by,
        #         updated_at = CURRENT_TIMESTAMP
        # """, (question, answer, rating, model, comment, submitted_by))
        cursor.execute("""
            INSERT INTO llm_ratings (question, answer, rating, model, comment, submitted_by)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (question, answer, rating, model, comment, submitted_by))

        conn.commit()
        globals.llm_logger.info("put_llm_rating successful")

    except psycopg2.Error as e:
        globals.llm_logger.error(f"PostgreSQL Error inserting/updating LLM rating: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": str(e)}, 500
    
    except Exception as e:
        globals.llm_logger.error(f"Error inserting/updating LLM rating: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": str(e)}, 500
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
           
    return {"success": True, "message": "LLM rating saved successfully"}


def get_llm_sources():
    """
    Retrieves all LLM sources from the PostgreSQL database.
    Returns:
        list[dict]: A list of dictionaries, each containing 'title', 'filename', and 'tags' for each source.
    """
    globals.llm_logger.info("get_llm_sources called")
    
    # PostgreSQL connection parameters
    db_config = {
        'host': 'localhost',
        'database': 'agwater',
        'user': 'agwater',
        'password': '*agwater!',
        'port': 5433
    }
    
    sources = []
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        cursor.execute("SELECT title, filename, tags FROM llm_sources")
        rows = cursor.fetchall()
        
        for row in rows:
            sources.append({
                "title": row[0],
                "filename": row[1],
                "tags": row[2].split(',') if row[2] else []
            })
            
    except psycopg2.Error as e:
        globals.llm_logger.error(f"PostgreSQL error retrieving LLM sources: {e}")
        return {"error": str(e)}, 500
    except Exception as e:
        globals.llm_logger.error(f"Error retrieving LLM sources: {e}")
        return {"error": str(e)}, 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            
    return sources


def get_llm_ratings():
    """
    Retrieves all LLM evaluation ratings from the PostgreSQL database.
    
    Returns:
        list[dict]: A list of dictionaries, each containing rating data with keys:
                   'id', 'question', 'answer', 'rating', 'model', 'comment', 
                   'submitted_by', 'created_at', 'updated_at'
    """
    globals.llm_logger.info("get_llm_ratings called")
    
    # PostgreSQL connection parameters
    db_config = {
        'host': 'localhost',
        'database': 'agwater',
        'user': 'agwater',
        'password': '*agwater!',
        'port': 5433
    }
    
    ratings = []
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        # Retrieve all columns from llm_ratings table
        cursor.execute("""
            SELECT * FROM llm_ratings 
            ORDER BY updated_at DESC
        """)
        rows = cursor.fetchall()
        
        for row in rows:
            ratings.append({
                "id": row[0],
                "question": row[1],
                "answer": row[2],
                "rating": row[3],
                "model": row[4],
                "comment": row[5],
                "submitted_by": row[6],
                "created_at": row[7].isoformat() if row[7] else None,
                "updated_at": row[8].isoformat() if row[8] else None
            })
            
    except psycopg2.Error as e:
        globals.llm_logger.error(f"PostgreSQL error retrieving LLM ratings: {e}")
        return {"error": str(e)}, 500
    except Exception as e:
        globals.llm_logger.error(f"Error retrieving LLM ratings: {e}")
        return {"error": str(e)}, 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    return ratings