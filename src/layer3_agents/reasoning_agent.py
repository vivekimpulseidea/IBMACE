from __future__ import annotations

from typing import Any, Dict, List, Optional


def _infer_protocol_config_directional(
    source: Dict[str, List[str]], target: Dict[str, List[str]]
) -> Optional[str]:
    """Direction-aware inference, only meaningful when Layer 2 confidently
    attributed source vs target (see layer2_nlp.direction). Distinguishes
    e.g. MQ->REST from REST->MQ, which the flat protocols/formats lists
    below cannot (they only know both are present, never which is which).
    Returns None -- not a guess -- when no directional rule matches, so the
    caller falls through to the existing flat-list heuristic."""
    src_protocols = source.get("protocols", [])
    tgt_protocols = target.get("protocols", [])
    src_formats = source.get("formats", [])
    tgt_formats = target.get("formats", [])

    if "MQ" in src_protocols and any(p in tgt_protocols for p in ("REST", "HTTP")):
        return "MQ_TO_HTTP_CONFIG"
    if any(p in src_protocols for p in ("REST", "HTTP")) and "MQ" in tgt_protocols:
        return "HTTP_TO_MQ_CONFIG"
    if "SOAP" in src_protocols and any(p in tgt_protocols for p in ("REST", "HTTP")):
        return "SOAP_TO_REST_CONFIG"
    if any(p in src_protocols for p in ("REST", "HTTP")) and "SOAP" in tgt_protocols:
        return "REST_TO_SOAP_CONFIG"
    if "XML" in src_formats and "JSON" in tgt_formats:
        return "XML_TO_JSON_TRANSFORM"
    if "JSON" in src_formats and "XML" in tgt_formats:
        return "JSON_TO_XML_TRANSFORM"
    if "Kafka" in src_protocols or "Kafka" in tgt_protocols:
        return "KAFKA_EVENT_CONFIG"
    return None


def _infer_protocol_config(protocols: List[str], formats: List[str]) -> str:
    if "MQ" in protocols and any(p in protocols for p in ("REST", "HTTP")):
        return "MQ_TO_HTTP_CONFIG"
    if "SOAP" in protocols and any(p in protocols for p in ("REST", "HTTP")):
        return "SOAP_TO_REST_CONFIG"
    if "XML" in formats and "JSON" in formats:
        return "XML_TO_JSON_TRANSFORM"
    if "Kafka" in protocols:
        return "KAFKA_EVENT_CONFIG"
    return "GENERIC_INTEGRATION_CONFIG"


def _infer_transformation_type(actions: List[str], formats: List[str]) -> str:
    if "transform" in actions and len(formats) >= 2:
        return "format_transformation"
    if "route" in actions:
        return "message_routing"
    if "map" in actions:
        return "field_mapping"
    return "integration_flow"


def infer_integration_strategy(
    cleaned_input: str,
    intents_and_entities: Dict[str, Any],
    domain_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    protocols = intents_and_entities.get("protocols", [])
    formats = intents_and_entities.get("formats", [])
    actions = intents_and_entities.get("actions", [])

    protocol_config = None
    if domain_metadata.get("direction_attributed"):
        protocol_config = _infer_protocol_config_directional(
            domain_metadata.get("source", {}), domain_metadata.get("target", {})
        )
    if protocol_config is None:
        protocol_config = _infer_protocol_config(protocols, formats)

    transformation_type = _infer_transformation_type(actions, formats)

    pattern_focus = []
    if "XML" in formats:
        pattern_focus.append("xml_mapping")
    if "JSON" in formats:
        pattern_focus.append("json_output")
    if "MQ" in protocols:
        pattern_focus.append("mq_listener")
    if not pattern_focus:
        pattern_focus.append("generic_esql")

    confidence = 0.6
    if protocols and formats:
        confidence += 0.15
    if domain_metadata.get("domain") != "general_integration":
        confidence += 0.1
    confidence = min(confidence, 0.95)

    return {
        "protocol_config": protocol_config,
        "transformation_type": transformation_type,
        "pattern_focus": pattern_focus,
        "confidence": round(confidence, 3),
        "summary": (
            f"Infer {transformation_type} using {protocol_config} "
            f"for {domain_metadata.get('domain', 'general_integration')}."
        ),
    }
