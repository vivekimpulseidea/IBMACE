from typing import TypedDict, Dict, Any, List

class PipelineState(TypedDict):
    raw_input: str
    cleaned_input: str
    intents_and_entities: Dict[str, Any]
    domain_metadata: Dict[str, Any]
    embeddings: List[float]
    execution_plan: List[str]
    agent_logs: List[str]
    errors: List[str]
    generated_artifacts: Dict[str, str]