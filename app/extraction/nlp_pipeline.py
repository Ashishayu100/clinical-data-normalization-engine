"""NLP pipeline for medical text processing."""

from __future__ import annotations
import re
from loguru import logger

try:
    import spacy
    from spacy.language import Language
except (ImportError, Exception):
    spacy = None
    Language = None


class NLPPipeline:
    """NLP pipeline for medical entity extraction using spaCy + custom rules."""

    def __init__(self, model_name: str = "en_core_web_sm"):
        self.nlp = None
        self.model_name = model_name
        self._load_model()

    def _load_model(self):
        if spacy is None:
            logger.warning("spaCy not installed, NLP features disabled")
            return
        try:
            self.nlp = spacy.load(self.model_name)
            logger.info(f"Loaded spaCy model: {self.model_name}")
        except OSError:
            logger.warning(f"Model {self.model_name} not found, using blank model")
            self.nlp = spacy.blank("en")

    def extract_entities(self, text: str) -> list[dict]:
        """Extract named entities from text."""
        if not self.nlp or not text:
            return []

        doc = self.nlp(text[:100000])  # Limit text length
        entities = []
        for ent in doc.ents:
            entities.append({
                "text": ent.text,
                "label": ent.label_,
                "start": ent.start_char,
                "end": ent.end_char,
            })
        return entities

    def extract_dates(self, text: str) -> list[str]:
        """Extract date patterns from text."""
        patterns = [
            r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}",
            r"\d{4}[/-]\d{1,2}[/-]\d{1,2}",
            r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}",
            r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}",
        ]
        dates = []
        for pattern in patterns:
            dates.extend(re.findall(pattern, text, re.IGNORECASE))
        return list(set(dates))

    def extract_numbers_with_units(self, text: str) -> list[dict]:
        """Extract numeric values with units (lab values, vitals, etc.)."""
        pattern = r"(\d+\.?\d*)\s*(mg/dl|g/dl|mmol/l|u/l|meq/l|mm\s*hg|bpm|%|kg|cm|ml|mg|mcg|iu/l|ng/ml|pg/ml|fl|x10[³⁹\^]?/?[uμ]?l)"
        matches = re.findall(pattern, text, re.IGNORECASE)
        return [{"value": m[0], "unit": m[1]} for m in matches]

    def extract_sections(self, text: str) -> dict[str, str]:
        """Split clinical document into sections."""
        section_headers = [
            "chief complaint", "history of present illness", "past medical history",
            "medications", "allergies", "physical examination", "vital signs",
            "assessment and plan", "assessment", "plan", "diagnosis", "diagnoses",
            "procedures", "operative findings", "discharge medications",
            "discharge instructions", "follow up", "hospital course",
            "laboratory", "lab results", "investigations", "impression",
            "findings", "recommendations", "billing summary",
        ]

        pattern = r"(?:^|\n)\s*(?:" + "|".join(re.escape(h) for h in section_headers) + r")\s*[:\-]?\s*"
        splits = re.split(f"({pattern})", text, flags=re.IGNORECASE)

        sections = {}
        current_header = "preamble"
        for part in splits:
            stripped = part.strip().lower().rstrip(":-").strip()
            if stripped in section_headers:
                current_header = stripped
            else:
                if current_header in sections:
                    sections[current_header] += " " + part.strip()
                else:
                    sections[current_header] = part.strip()

        return {k: v for k, v in sections.items() if v.strip()}

    def split_sentences(self, text: str) -> list[str]:
        """Split text into sentences."""
        if self.nlp:
            doc = self.nlp(text[:50000])
            return [sent.text.strip() for sent in doc.sents if sent.text.strip()]
        # Fallback regex
        return [s.strip() for s in re.split(r'[.!?]+', text) if s.strip()]
