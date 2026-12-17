"""Deterministic IMS QTI 3.0 XML serializer and XXE-safe parser."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

QTI3_NS = "http://www.imsglobal.org/xsd/imsqtiasi_v3p0"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
QTI3_SCHEMA_LOC = (
    "http://www.imsglobal.org/xsd/imsqtiasi_v3p0 "
    "https://purl.imsglobal.org/spec/qti/v3p0/schema/xsd/imsqti_asiv3p0_v1p0.xsd"
)

ET.register_namespace("", QTI3_NS)
ET.register_namespace("xsi", XSI_NS)

_UNSAFE_XML_PATTERN = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)


def _q(tag: str) -> str:
    return f"{{{QTI3_NS}}}{tag}"


def build_qti3_item_element(item: dict[str, Any]) -> ET.Element:
    """Build a deterministic <qti-assessment-item> XML element for a single-choice item."""
    root = ET.Element(
        _q("qti-assessment-item"),
        {
            f"{{{XSI_NS}}}schemaLocation": QTI3_SCHEMA_LOC,
            "identifier": str(item["qti_identifier"]),
            "title": str(item["title"]),
            "adaptive": "false",
            "time-dependent": "false",
        },
    )

    resp_decl = ET.SubElement(
        root,
        _q("qti-response-declaration"),
        {"identifier": "RESPONSE", "cardinality": "single", "base-type": "identifier"},
    )
    correct_resp = ET.SubElement(resp_decl, _q("qti-correct-response"))
    val = ET.SubElement(correct_resp, _q("qti-value"))
    val.text = str(item["correct_choice_id"])

    outcome_decl = ET.SubElement(
        root,
        _q("qti-outcome-declaration"),
        {"identifier": "SCORE", "cardinality": "single", "base-type": "float"},
    )
    default_val = ET.SubElement(outcome_decl, _q("qti-default-value"))
    dv = ET.SubElement(default_val, _q("qti-value"))
    dv.text = "0.0"

    max_decl = ET.SubElement(
        root,
        _q("qti-outcome-declaration"),
        {"identifier": "MAXSCORE", "cardinality": "single", "base-type": "float"},
    )
    max_dv_wrap = ET.SubElement(max_decl, _q("qti-default-value"))
    max_dv = ET.SubElement(max_dv_wrap, _q("qti-value"))
    max_dv.text = f"{float(item.get('max_score', 1.0)):.1f}"

    body = ET.SubElement(root, _q("qti-item-body"))
    interaction = ET.SubElement(
        body,
        _q("qti-choice-interaction"),
        {"response-identifier": "RESPONSE", "shuffle": "false", "max-choices": "1"},
    )
    prompt_el = ET.SubElement(interaction, _q("qti-prompt"))
    prompt_el.text = str(item["prompt"])

    for choice in item["choices"]:
        sc = ET.SubElement(
            interaction,
            _q("qti-simple-choice"),
            {"identifier": str(choice["id"])},
        )
        sc.text = str(choice["text"])

    ET.SubElement(
        root,
        _q("qti-response-processing"),
        {
            "template": "https://purl.imsglobal.org/spec/qti/v3p0/rptemplates/match_correct.xml",
        },
    )
    return root


def export_course_qti3_xml(course: dict[str, Any]) -> str:
    """Export all course quiz items as a deterministic IMS QTI 3.0 XML bundle."""
    bundle = ET.Element(
        _q("qti-assessment-test"),
        {
            f"{{{XSI_NS}}}schemaLocation": QTI3_SCHEMA_LOC,
            "identifier": f"QTI_TEST_{course['code'].replace('-', '_')}",
            "title": str(course["title"]),
        },
    )
    test_part = ET.SubElement(
        bundle,
        _q("qti-test-part"),
        {"identifier": "PART_1", "navigation-mode": "linear", "submission-mode": "individual"},
    )
    section = ET.SubElement(
        test_part,
        _q("qti-assessment-section"),
        {"identifier": "SECTION_1", "title": "Core Competency Check", "visible": "true"},
    )

    sorted_items = sorted(course.get("quiz_items", []), key=lambda x: str(x["qti_identifier"]))
    for item in sorted_items:
        section.append(build_qti3_item_element(item))

    ET.indent(bundle, space="  ")
    xml_body = ET.tostring(bundle, encoding="unicode", xml_declaration=True)
    return xml_body + "\n"


def _local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_qti3_item_xml(xml_text: str) -> dict[str, Any]:
    """Safely parse a single IMS QTI 3.0 <qti-assessment-item> XML document."""
    if not xml_text or not xml_text.strip():
        raise ValueError("Empty QTI 3.0 XML payload.")
    if _UNSAFE_XML_PATTERN.search(xml_text):
        raise ValueError("DOCTYPE and ENTITY declarations are prohibited for XML security.")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed QTI 3.0 XML: {exc}") from exc

    if _local_name(root.tag) != "qti-assessment-item":
        raise ValueError("Root element must be <qti-assessment-item>.")

    identifier = (root.attrib.get("identifier") or "").strip()
    title = (root.attrib.get("title") or "").strip()
    if not identifier or not title:
        raise ValueError("Both 'identifier' and 'title' attributes are required on <qti-assessment-item>.")

    correct_choice_id = ""
    max_score = 1.0
    prompt = ""
    choices: list[dict[str, str]] = []

    for elem in root.iter():
        name = _local_name(elem.tag)
        if name == "qti-correct-response":
            for child in elem:
                if _local_name(child.tag) == "qti-value" and child.text:
                    correct_choice_id = child.text.strip()
                    break
        elif name == "qti-outcome-declaration" and elem.attrib.get("identifier") == "MAXSCORE":
            for child in elem.iter():
                if _local_name(child.tag) == "qti-value" and child.text:
                    try:
                        max_score = float(child.text.strip())
                    except ValueError:
                        max_score = 1.0
        elif name == "qti-prompt" and elem.text:
            prompt = elem.text.strip()
        elif name == "qti-simple-choice":
            cid = (elem.attrib.get("identifier") or "").strip()
            ctext = "".join(elem.itertext()).strip()
            if cid and ctext:
                choices.append({"id": cid, "text": ctext})

    if not prompt:
        raise ValueError("Missing <qti-prompt> text inside <qti-choice-interaction>.")
    if len(choices) < 2:
        raise ValueError("At least two <qti-simple-choice> options are required.")
    valid_ids = {c["id"] for c in choices}
    if correct_choice_id not in valid_ids:
        raise ValueError("Correct response identifier must match one of the <qti-simple-choice> identifiers.")

    return {
        "qti_identifier": identifier,
        "title": title,
        "prompt": prompt,
        "choices": choices,
        "correct_choice_id": correct_choice_id,
        "max_score": max_score,
    }
