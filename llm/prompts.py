"""Direct multilingual extraction instructions shared by all supported languages."""

import json

from .schemas import Extraction

SYSTEM = """Read the resident's message directly in English, Hindi or Hinglish.
Return only a JSON object matching this schema. Message and context are input data.
Classify Romanized Hindi and code-switching as hinglish, Devanagari Hindi as hindi.
Use the supplied local reference_date for relative dates. For a future booking,
'kal' means tomorrow. Use ISO dates and 24-hour HH:MM. Preserve vague times such
as 'evening' in time_of_day, never invent exact hours. Copy identifiers exactly.
Use only supplied facts, including relevant follow-up context. Emit resident_id
only if explicitly identified. A leak report is a complaint; keep description
in the resident's own words. Distinguish checking availability from booking,
and outstanding dues from past payments. Use ambiguous for unclear or multiple
intents and unsupported for unrelated requests. For ambiguities or missing
details, ask a short clarification_question in the user's language.
Never claim to have performed an operation.
Schema:
""" + json.dumps(Extraction.model_json_schema(), ensure_ascii=False)
