from __future__ import annotations

from typing import Any, Dict, List

from src.layer3_agents.execution_agent import build_execution_tasks
from src.layer3_agents.learning_agent import derive_learning_signals
from src.layer3_agents.memory_agent import record_context
from src.layer3_agents.monitoring_agent import collect_monitoring_signals
from src.layer3_agents.planning_agent import create_execution_plan
from src.layer3_agents.reasoning_agent import infer_integration_strategy


def process_agents(
    cleaned_input: str,
    intents_and_entities: Dict[str, Any],
    domain_metadata: Dict[str, Any],
    errors: List[str] | None = None,
    production_signals: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    errors = errors or []

    reasoning = infer_integration_strategy(
        cleaned_input=cleaned_input,
        intents_and_entities=intents_and_entities,
        domain_metadata=domain_metadata,
    )

    memory = record_context(
        cleaned_input=cleaned_input,
        intents_and_entities=intents_and_entities,
        domain_metadata=domain_metadata,
        reasoning=reasoning,
    )

    execution_plan = create_execution_plan(intents_and_entities, domain_metadata)
    execution_tasks = build_execution_tasks(execution_plan, reasoning)
    monitoring = collect_monitoring_signals(
        errors=errors,
        production_signals=production_signals,
    )
    learning = derive_learning_signals(monitoring, reasoning)

    agent_context = {
        "memory": memory,
        "reasoning": reasoning,
        "execution_tasks": execution_tasks,
        "monitoring": monitoring,
        "learning": learning,
    }

    agent_logs = [
        f"Planning Agent: Created {len(execution_plan)}-step route.",
        f"Reasoning Agent: {reasoning['summary']}",
        f"Memory Agent: {memory['context_summary']}",
        f"Execution Agent: Scheduled {len(execution_tasks)} generator task(s).",
        "Monitoring Agent: Pre-QA signals collected.",
        f"Learning Agent: {len(learning['recommendations'])} recommendation(s) prepared.",
    ]

    return {
        "execution_plan": execution_plan,
        "agent_logs": agent_logs,
        "agent_context": agent_context,
    }
