import os
import json
import logging
import globals
from flask import request, Response, jsonify, send_file, stream_with_context
from apiflask import APIBlueprint
from pydantic import BaseModel, Field
from services.llm_service import get_llm_output, get_llm_output_stream, get_llm_output_without_RAG, get_llm_output_stream_without_RAG
from services.llm_service import get_llm_models, put_llm_source2, get_titles_from_filenames, DEFAULT_LLM
from services.llm_service import get_llm_sources, test_llm, test_llm_streaming, put_llm_rating, get_llm_ratings, retrieve_relevant_chunks
from services.llm_service import classify_question_type, fetch_smarttap_evidence, confirm_smarttap_evidence

#bp = Blueprint('llm', __name__)
bp = APIBlueprint('llm', __name__, tag='Retrieval-Augmented Generation Large Language Model (RAG-LLM) Services')


# Store a list of all of the API routes that do not require API key validation
# This is used in app.py to skip authentication for these routes, especially with the APIFlask documentation page.
authorized_routes = []


def _with_smarttap_meta_stream(generator, smarttap_meta):
    """
    Pass through every line get_llm_output_stream()/get_llm_output_stream_without_RAG()
    yields unchanged, then append one extra line with SmartTap's chart/data if the
    question was answered with SmartTap's help. Existing consumers that only look at
    the llm_response/document_info lines are unaffected.
    """
    for line in generator:
        yield line
    if smarttap_meta:
        yield json.dumps({"content_type": "smarttap_info", **smarttap_meta}) + "\n"


def _resolve_smarttap_result(smarttap_result, original_query):
    """
    Interpret a SmartTap /api/query or /api/confirmation/confirm result.

    Returns (short_circuit_response, additional_data, smarttap_meta):
      - short_circuit_response: a Flask response to return immediately as-is
        (clarification/confirmation), or None to continue on to the LLM call.
      - additional_data: dict to feed the LLM as grounding context, or None if
        SmartTap had nothing usable (caller should fall back to a plain answer).
      - smarttap_meta: chart/data fields to attach to the final chat response, or None.
    """
    if not smarttap_result:
        return None, None, None

    if smarttap_result.get("needs_clarification"):
        return Response(json.dumps({
            "content_type": "smarttap_clarification",
            "clarification_prompt": smarttap_result.get("clarification_prompt"),
            "clarification_fields": smarttap_result.get("clarification_fields"),
            "spec": smarttap_result.get("spec"),
            "original_query": original_query,
        }) + "\n", mimetype='application/json'), None, None

    if smarttap_result.get("needs_confirmation"):
        return Response(json.dumps({
            "content_type": "smarttap_confirmation",
            "confirmation_prompt": smarttap_result.get("confirmation_prompt"),
            "spec": smarttap_result.get("spec"),
            "original_query": original_query,
        }) + "\n", mimetype='application/json'), None, None

    if smarttap_result.get("success"):
        additional_data = {
            "smarttap_summary": smarttap_result.get("summary"),
            "smarttap_explanation": smarttap_result.get("explanation"),
        }
        smarttap_meta = {
            "chart_image_url": smarttap_result.get("chart_image_url"),
            "chart_model": smarttap_result.get("chart_model"),
            "data_preview": smarttap_result.get("data_preview"),
        }
        return None, additional_data, smarttap_meta
    if smarttap_result.get("error"):
        # SmartTap understood the question and ran it, but has no data for it
        # (e.g. "Local OpenET dataset is not present..."). Show that message
        # directly instead of silently falling back to an ungrounded RAG answer.
        return Response(json.dumps({
            "content_type": "smarttap_error",
            "error": smarttap_result.get("error"),
            "original_query": original_query,
        }) + "\n", mimetype='application/json'), None, None


    return None, None, None


def _smarttap_text(additional_data):
    summary = (additional_data or {}).get("smarttap_summary")
    explanation = (additional_data or {}).get("smarttap_explanation")
 
    parts = []
 
    if summary:
        parts.append(str(summary).strip())
 
    if explanation and str(explanation).strip() not in parts:
        parts.append(str(explanation).strip())
 
    return "\n\n".join(parts)
 
 
def _smarttap_only_stream(additional_data, smarttap_meta):
    text = _smarttap_text(additional_data)
 
    if text:
        yield json.dumps({
            "content_type": "llm_response",
            "llm_response": text,
            "done": True,
        }) + "\n"
 
    if smarttap_meta:
        yield json.dumps({
            "content_type": "smarttap_info",
            **smarttap_meta
        }) + "\n"
 
 
def _smarttap_only_response(additional_data, smarttap_meta):
    payload = {
        "content_type": "llm_response",
        "llm_response": _smarttap_text(additional_data),
        "referenced_documents": [],
        "referenced_titles": [],
    }
 
    if smarttap_meta:
        payload.update(smarttap_meta)
 
    return Response(
        json.dumps(payload),
        mimetype="application/json"
    )


# Define the Pydantic model for LLM chat history
class LLMChatHistoryItem(BaseModel):
    question: str = Field(..., description="The user's question.")
    answer: str = Field(..., description="The LLM's answer to the question.")

# Define the Pydantic model for LLM chat input
class LLMChatInput(BaseModel):
    query: str = Field(..., description="The user's question to be processed by the LLM.")
    additional_data: dict = Field({}, description="A dictionary of additional data to be passed to the LLM.")
    model: str = Field(DEFAULT_LLM, description=f"The name of the LLM model to use. Defaults to {DEFAULT_LLM}.")
    stream: bool = Field(False, description="Whether to stream the response from the LLM. Defaults to False.")
    chat_history: list[LLMChatHistoryItem] = Field([], description="The chat history as a list of question-answer pairs.")
    num_chunks: int = Field(10, description="The number of chunks to retrieve from the vector database. Defaults to 10.", ge=0)
    use_RAG: bool = Field(True, description="Whether to use Retrieval-Augmented Generation (RAG). Defaults to True.")

# Define the Pydantic model for LLM chat output
class LLMChatStreamingOutput(BaseModel):
    chunk: str = Field(..., description="A chunk of the LLM's response.")
    done: bool = Field(..., description="Indicates if this is the final chunk.")


@bp.route("/llm/test", methods=["POST"])
@bp.doc(hide=True)
@bp.input(LLMChatInput, location='json')
def llm_test_route(json_data):
    """
    Route to test the LLM service. Can also be used to test the Pydantic input and output models.
    """
    globals.llm_logger.info("llm_test_route called")
    #json_data = request.get_json()
    # Gather the user's query and other parameters from the request
    #query = request.args.get('query', 'What is the capital of France?')
    # query = request.get_json().get('query', 'What is the capital of France?')
    query = json_data.query
    #model = request.args.get('model', DEFAULT_LLM)
    #model = request.get_json().get('model', DEFAULT_LLM)
    model = json_data.model

    # Check if the user wants to stream the response
    #stream = request.args.get('stream', '0')
    # stream = request.get_json().get('stream', False)
    stream = json_data.stream

    # Retrieve the chat history from the request body.
    # The chat history is expected to be a JSON string that can be parsed into a list
    #history = request.get_json().get('chat_history', [])
    history = json_data.chat_history

    globals.llm_logger.info(f"llm_test_route: query: {query}, model: {model}, stream: {stream}, history: {history}")

    if not query:
        return {"error": "Prompt cannot be empty"}, 400
    
    if stream:
        globals.llm_logger.info(f"llm_test_route: Calling test_llm_streaming")
        # If streaming is enabled, we need to return a streaming response
        response = test_llm_streaming({
            'user_query': query,
            'llm_model': model,
            'chat_history': history,
        })

        #return Response(response, mimetype='application/json')
        return Response(stream_with_context(response), mimetype='application/json')
    else:
        globals.llm_logger.info(f"llm_test_route: Calling test_llm")
        response = test_llm({
            'user_query': query,
            'llm_model': model,
            'chat_history': history,
        })

        return Response(response, mimetype='application/json')
        #return Response(jsonify(response), mimetype='application/json')


@bp.route("/llm/chat", methods=["POST"])
# @bp.input(LLMChatInput, location='json')
def llm_chat_route():
    """
    Route to handle chat requests to the LLM service and return responses based on the user's query.
    
    This route accepts a user's query and other parameters,
    passes them to the LLM service, and returns the response. The user can choose to stream the response or
    receive it all at once. Additionally, the user can provide chat history to maintain context across the
    conversation, specify the number of chunks to retrieve from the vector database for RAG, and choose
    whether to use RAG or not.

    For some use-cases, the user may want to include additional information or data, such
    as recent or historic drought data, stream flow data, snowpack data, etc. In these cases, the user can
    include this information as an optional parameter in the request body.

    To use this route, the user must send a POST request with a JSON body containing:
    - query (str): The user's question to be processed by the LLM.
    - additional_data (dict, optional): A dictionary of additional data to provide to the LLM for context.
        This can include recent or historic drought data, stream flow data, snowpack data, temperature data, etc.
    - llm_model (str, optional): The name of the LLM model to use. Defaults to DEFAULT_LLM.
    - stream (bool, optional): Whether to stream the response from the LLM. Defaults to True.
    - chat_history (list[dict], optional): The chat history as a list of question-answer pairs. 
    - num_chunks (int, optional): The number of chunks to retrieve from the vector database for RAG. Defaults to 10.
    - use_RAG (bool, optional): Whether to use Retrieval-Augmented Generation (RAG). Defaults to True.

    When the request is received, the route will send the parameters to the LLM service and return the response.
    If streaming is enabled, the route will return a streaming response that sends chunks of the LLM's response
    as they are generated, as well as a final JSON message containing the referenced documents and titles.
    
    If streaming is not enabled, the route will return the full response, including the referenced documents and titles, once it is complete.
    """
    # This API endpoint can be tested using the following command:
    # curl -X POST -H "X-API-Key: <AGWATER_API_KEY>" -H "Content-Type: application/json" -d @./services/llm_chat_test_input.json https://agwater.org:5556/llm/chat 
    globals.llm_logger.info("llm_chat_route called")
    # Gather the user's query and other parameters from the request
    #json_data = request.get_json()
    #query = request.args.get('query', '')
    query = request.get_json().get('query', '')
    #query = json_data.user_query

    additional_data = request.get_json().get('additional_data', {})

    # If the user doesn't provide an LLM model to use, default to the one specified in DEFAULT_LLM
    #model = request.args.get('model', DEFAULT_LLM)
    model = request.get_json().get('model', DEFAULT_LLM)
    #model = json_data.llm_model

    # Check if the user wants to stream the response
    #stream = request.args.get('stream', '1')
    stream = request.get_json().get('stream', True)
    #stream = json_data.stream
    if stream == 1:
        stream = True
    else:
        stream = False

    # Check if the user wants to specify the number of chunks to retrieve from the vector database
    # If the user doesn't provide a value for num_chunks, we default to 5.
    num_chunks = request.get_json().get('num_chunks', 10)
    #num_chunks = json_data.num_chunks

    # Chat history can be passed as a JSON string in the request body. If no chat history is provided, we default to an empty list.
    # This allows the LLM to maintain context across the entire conversation.
    # More than that, the chat history can easily be saved by the user and reused later to continue the conversation.
    
    # The chat history is expected to be a JSON string that can be parsed into a list
    # Example: [{"question": "What is drip irrigation?", "answer": "Drip irrigation is a method of irrigation..."}]
    # If no chat history is provided, we default to an empty list.
    #chat_history = request.args.get('chat_history', '[]')

    # IMPORTANT: Since the chat history can be quite large, we don't want to pass it as a query parameter.
    # Instead, we expect it to be passed as a JSON string in the request body.
    # This allows us to handle larger chat histories without running into URL length limitations.
    # If the chat history is not provided, we default to an empty list
    history = request.get_json().get('chat_history', [])
    #history = json_data.chat_history


    # Check if the user wants to use the RAG (Retrieval-Augmented Generation) feature.
    # If the user doesn't provide a value for RAG, we default to True.
    # This means that the LLM will use the context from the ChromaDB vector database
    # to generate a more informed response.
    use_RAG = request.get_json().get('use_RAG', True)
    #use_RAG = json_data.use_RAG

    # Print the chat history for debugging purposes
    globals.llm_logger.info(f"llm_chat_route: query: {query}, model: {model}, stream: {stream}, num_chunks: {num_chunks}, chat_history: {history}")

    # A confirmation reply carries back the spec SmartTap resolved earlier and the
    # original question text (both were handed to the caller in the prior
    # "smarttap_confirmation" response below), plus a boolean saying the user confirmed it.
    pending_spec = request.get_json().get('pending_spec')
    confirm = bool(request.get_json().get('confirm', False))
    original_query = request.get_json().get('original_query') or query

    if not query and not (pending_spec and confirm):
        return {"error": "Prompt cannot be empty"}, 400

    # SmartTap integration: SmartTap already runs as its own internal service (see
    # services/llm_service.SMARTTAP_API_URL). Classify the question, and for a
    # data/advisory question, fetch evidence from SmartTap so the LLM answer below
    # comes back grounded in it. If the caller already supplied their own
    # additional_data, we leave it alone and skip this (existing callers are unaffected).
    # This does not change the /llm/chat request or response contract; smarttap_meta
    # below only adds optional extra fields to the JSON already returned.
    smarttap_meta = None
    short_circuit = None
    additional_data_override = None

    if pending_spec and confirm:
        # The user confirmed a pending SmartTap query from a previous turn; SmartTap
        # has not fetched any data until now, so this is where that actually happens.
        globals.llm_logger.info("llm_chat_route: confirming pending SmartTap query")
        smarttap_result = confirm_smarttap_evidence(pending_spec, original_query)
        query = original_query
        short_circuit, additional_data_override, smarttap_meta = _resolve_smarttap_result(smarttap_result, original_query)

    elif not additional_data:
        question_type = classify_question_type(query, model)
        globals.llm_logger.info(f"llm_chat_route: question classified as '{question_type}'")
        if question_type in ("data_request"):
            smarttap_result = fetch_smarttap_evidence(query)
            short_circuit, additional_data_override, smarttap_meta = _resolve_smarttap_result(smarttap_result, query)

    if short_circuit:
        return short_circuit
    if additional_data_override is not None:
        additional_data = additional_data_override

    # ============================================================
    # SmartTap-only response for data_request queries
    # If SmartTap successfully returned data, DO NOT call RAG/LLM.
    # ============================================================
    if smarttap_meta is not None:
        globals.llm_logger.info("llm_chat_route: SmartTap success - returning SmartTap-only response")
    
        if stream:
            return Response(
                stream_with_context(
                    _smarttap_only_stream(
                        additional_data,
                        smarttap_meta
                    )
                ),
                mimetype='text/event-stream'
            )
    
        return _smarttap_only_response(
            additional_data,
            smarttap_meta
        )
 

    # Collect the parameters from the request and combine them into a JSON string to then pass to the LLM service
    #parameters = json.dumps({"user_query": query, "llm_model": model, "stream": stream})

    # Pass the parameters to the LLM service to get the output
    # Assuming parameters is a JSON string, we can parse it directly


    if stream:
        globals.llm_logger.info("Streaming response enabled")
        # If streaming is enabled, we need to return a streaming response
        if use_RAG:
            # If RAG is enabled, we use the get_llm_output_stream function
            globals.llm_logger.info("RAG enabled, using get_llm_output_stream")
            generator = get_llm_output_stream({
                'user_query': query,
                'additional_data': additional_data,
                'llm_model': model,
                'num_chunks': num_chunks,
                'chat_history': history,
            })
        else:
            # If RAG is not enabled, we use the get_llm_output_stream_without_RAG function
            globals.llm_logger.info("RAG disabled, using get_llm_output_stream_without_RAG")
            generator = get_llm_output_stream_without_RAG({
                'user_query': query,
                'additional_data': additional_data,
                'llm_model': model,
                'num_chunks': num_chunks,
                'chat_history': history,
            })
        return Response(stream_with_context(_with_smarttap_meta_stream(generator, smarttap_meta)), mimetype='text/event-stream') #, content_type='application/json')


    # If streaming is not enabled, we can return a regular response
    else:
        globals.llm_logger.info("Streaming response disabled")
        try:
            if use_RAG:
                # If RAG is enabled, we use the get_llm_output function
                globals.llm_logger.info("RAG enabled, using get_llm_output")
                response = get_llm_output({
                    'user_query': query,
                    'additional_data': additional_data,
                    'llm_model': model,
                    'num_chunks': num_chunks,
                    'chat_history': history,
                })
            else:
                # If RAG is not enabled, we use the get_llm_output_without_RAG function
                globals.llm_logger.info("RAG disabled, using get_llm_output_without_RAG")
                response = get_llm_output_without_RAG({
                    'user_query': query,
                    'additional_data': additional_data,
                    'llm_model': model,
                    'num_chunks': num_chunks,
                    'chat_history': history,
                })

            if smarttap_meta:
                payload = json.loads(response)
                payload.update(smarttap_meta)
                response = json.dumps(payload)

            #return {"success": "Success", "response": json_response}, 200
            return Response(response, mimetype='application/json') #, content_type='application/json')

        except Exception as ollama_error:
            return {"error": f"Ollama Error: {str(ollama_error)}"}, 500


# Define the Pydantic model for LLM models output
class LLMModelsResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    models: list[str] = Field(..., description="The list of available LLM models.")

authorized_routes.append('/llm/models')
@bp.route("/llm/models")
@bp.output(LLMModelsResponse)
def llm_models_route():
    """
    Route to get available LLM models for the LLM service.
    """
    globals.llm_logger.info("llm_models_route called")
    models = get_llm_models()
    return {"success": True, "models": models}, 200


@bp.route("/llm/submit_source", methods=["POST"])
def llm_submit_source_route():
    """
    Route to submit a new LLM source to the database.
    Expects JSON body with 'title', 'source_locators', and 'tags' (list).
    """
    # Get the title
    title = request.form.get('title')
    if not title:
        return jsonify({'error': 'Missing title'}), 400

    # Get the tags (they come as a JSON string)
    tags_json = request.form.get('tags')
    if not tags_json:
        return jsonify({'error': 'Missing tags'}), 400

    try:
        tags = json.loads(tags_json)
    except Exception as e:
        return jsonify({'error': 'Invalid tags JSON'}), 400

    # Get the file
    file = request.files.get('pdf')
    if not file:
        return jsonify({'error': 'Missing PDF file'}), 400

    return put_llm_source2(title, file, tags)


# Define the Pydantic model for titles from filenames input and output
class TitlesFromFilenamesRequest(BaseModel):
    filenames: list[str] = Field(..., description="The list of filenames to retrieve titles for.")

class TitlesFromFilenamesResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    titles: list[str] = Field(..., description="The list of titles corresponding to the filenames.")

authorized_routes.append('/llm/titles_from_filenames')
@bp.route("/llm/titles_from_filenames", methods=["GET"])
@bp.input(TitlesFromFilenamesRequest, location="query")
@bp.output(TitlesFromFilenamesResponse)
def llm_titles_from_filenames_route(query_data):
    """
    Route to get the title of a source by its locator (i.e., its filename).
    Expects 'filenames' as a query parameter (comma-separated list).
    """
    # files = []
    # filenames = request.args.get('filenames')
    files = query_data.filenames
    
    # if filenames:
    #     files = filenames.split(',')

    # if not filenames:
    if not files:
        return jsonify({'error': 'Missing filename'}), 400

    titles, msg = get_titles_from_filenames(files)

    if titles is None:
        return jsonify({'success': False, 'message': msg}), 500
    
    return jsonify({'success': True,'titles': titles}), 200



authorized_routes.append('/llm/sources')
@bp.route("/llm/sources", methods=["GET"])
def get_llm_sources_route():
    """
    Route to get all LLM sources.
    """
    result = get_llm_sources()
    return jsonify({"success": True, "sources": result}), 200



authorized_routes.append('/llm/source')
@bp.route("/llm/source", methods=["GET"])
def llm_get_source_route():
    """
    Service to return a PDF file by filename as 'application/pdf'.

    Args:
        pdf_filename (str): The name of the PDF file to return.

    Returns:
        Flask response: The PDF file with correct MIME type, or error if not found.
    """
    filename = request.args.get('filename')

    globals.llm_logger.info(f"llm_get_source_route: filename: {filename}")

    # Adjust the path as needed to your PDF storage directory
    pdf_dir = "D:\\AgWater-RAG-LLM\\source_materials"
    pdf_path = os.path.join(pdf_dir, filename)

    if not os.path.isfile(pdf_path):
        return {"error": f"File {pdf_path} not found."}, 404

    globals.llm_logger.info(f"llm_get_source_route: Returning PDF file: {pdf_path}")

    # Use Flask's send_file to return the PDF file with the correct MIME type
    # This will also handle setting the correct headers for downloading the file
    # and ensure that the file is served as a binary stream.
    # The mimetype 'application/pdf' is set to indicate that the file is a PDF.
    return send_file(pdf_path, mimetype='application/pdf')


# Define the Pydantic model for LLM rating input
class LLMRatingInput(BaseModel):
    question: str = Field(..., description="The question that was asked.")
    answer: str = Field(..., description="The answer provided by the LLM.")
    rating: int = Field(..., description="The rating given to the answer.")
    model: str = Field(..., description="The LLM model used to generate the answer.")
    comment: str = Field(..., description="Additional comments about the rating.")
    submitted_by: str = Field(..., description="The user who submitted the rating.")

@bp.route("/llm/rating", methods=["POST"])
def llm_put_rating_route():
    """
    Endpoint to add a rating to an answer generated by the RAG-LLM system from a prompt.

    The request body must include the following parameters:
        - question: The question that was asked.
        - answer: The answer provided by the LLM.
        - rating: The rating given to the answer.
        - model: The LLM model used to generate the answer.
        - comment: Additional comments about the rating.
        - submitted_by: The user who submitted the rating.
    """
    globals.llm_logger.info("llm_put_rating_route called")
    body = request.get_json()
    if not body:
        return {"error": "Request body is required."}, 400

    # Extract parameters from the request body
    # If any of these are missing, we return an error
    # question, answer, rating, and context are all required
    if not isinstance(body, dict):
        return {"error": "Request body must be a JSON object."}, 400

    # Extract parameters from the request body
    # If any of these are missing, we return an error
    if not all(key in body for key in ['question', 'answer', 'rating', 'model', 'comment', 'submitted_by']):
        return {"error": "Missing required parameters."}, 400

    question = body['question']
    answer = body['answer']
    rating = body['rating']
    model = body['model']
    comment = body['comment']
    submitted_by = body['submitted_by']

    # add the rating to a database or some storage
    result = put_llm_rating(question, answer, rating, model, comment, submitted_by)  # returns {"success": True, "message": "LLM rating saved successfully"}
    globals.llm_logger.info(json.dumps(result))
   
    return jsonify(result), 200


# Define the Pydantic model for LLM ratings output
class LLMRatingEntry(BaseModel):
    id: int = Field(..., description="The unique identifier of the rating entry.")
    question: str = Field(..., description="The question that was asked.")
    answer: str = Field(..., description="The answer provided by the LLM.")
    rating: int = Field(..., description="The rating given to the answer.")
    model: str = Field(..., description="The LLM model used to generate the answer.")
    comment: str = Field(..., description="Additional comments about the rating.")
    submitted_by: str = Field(..., description="The user who submitted the rating.")
    created_at: str = Field(..., description="The timestamp when the rating was created.")
    updated_at: str = Field(..., description="The timestamp when the rating was last updated.")

class LLMRatingsResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    ratings: list[LLMRatingEntry] = Field(..., description="The list of LLM rating entries.")

authorized_routes.append('/llm/ratings')
@bp.route("/llm/ratings", methods=["GET"])
# @bp.output(LLMRatingsResponse)
def llm_get_ratings_route():
    """
    Route to retrieve all LLM evaluation ratings from the database.

    This route returns all of the RAG-LLM tests and their associated evaluations and ratings from the database.
    These include the question asked, the answer provided by the LLM, the rating given, the model used, any comments, and the user who submitted the rating.
    """
    globals.llm_logger.info("llm_get_ratings_route called")
    
    try:
        result = get_llm_ratings()
        
        # Check if result contains an error
        if isinstance(result, tuple) and len(result) == 2:
            error_dict, status_code = result
            return jsonify(error_dict), status_code
        
        # Success case - result is a list of ratings
        globals.llm_logger.info(f"Retrieved {len(result)} rating records")
        return jsonify({"success": True, "ratings": result}), 200
        
    except Exception as e:
        globals.llm_logger.error(f"Error in llm_get_ratings_route: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


