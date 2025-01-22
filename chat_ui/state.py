from typing_extensions import TypedDict
from typing_extensions import Annotated

#basic application state consisting of user question, translated query, result of query, and answer given back to user
class State(TypedDict):
    question: str
    query: str
    result: str
    answer: str




class QueryOutput(TypedDict):
    """Generated SQL query."""

    query: Annotated[str, ..., "Syntactically valid SQL query."]
