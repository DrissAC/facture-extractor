"""Appel au LLM pour transformer le contenu d'une facture en données structurées.

Compatible avec l'API OpenAI et toute API « OpenAI-compatible »
(Mistral, Ollama, LM Studio…) via la variable OPENAI_BASE_URL.
"""

from __future__ import annotations

import json
import os

from openai import OpenAI
from pydantic import ValidationError

from .pdf_reader import ContenuPDF
from .schema import Facture

DEFAULT_MODEL = "gpt-4.1-mini"

SYSTEM_PROMPT = """Tu es un assistant comptable. On te donne le contenu d'une facture française.
Extrais les informations demandées et réponds UNIQUEMENT avec un objet JSON valide
respectant ce schéma :

{schema}

Règles :
- Dates au format AAAA-MM-JJ.
- Montants en nombres décimaux (point comme séparateur, sans symbole €).
- Si la facture est exonérée de TVA (ex. « TVA non applicable, art. 293 B du CGI »),
  montant_tva = 0 et taux_tva = 0.
- Si une information est absente, mets null (champs optionnels uniquement).
- N'invente rien : recopie les valeurs telles qu'elles figurent sur la facture."""


class ExtracteurLLM:
    def __init__(self, model: str | None = None, max_essais: int = 2):
        self.client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL") or None,
        )
        self.model = model or os.getenv("OPENAI_MODEL", DEFAULT_MODEL)
        self.max_essais = max_essais
        schema = json.dumps(Facture.model_json_schema(), ensure_ascii=False, indent=2)
        self.system_prompt = SYSTEM_PROMPT.format(schema=schema)

    def _message_utilisateur(self, contenu: ContenuPDF) -> dict:
        if not contenu.est_scanne:
            return {"role": "user", "content": f"Contenu de la facture :\n\n{contenu.texte}"}
        parts: list[dict] = [{"type": "text", "text": "Voici la facture (scannée) :"}]
        for img in contenu.images_b64:
            parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img}"}})
        return {"role": "user", "content": parts}

    def extraire(self, contenu: ContenuPDF) -> Facture:
        messages = [
            {"role": "system", "content": self.system_prompt},
            self._message_utilisateur(contenu),
        ]
        derniere_erreur: Exception | None = None

        for _ in range(self.max_essais):
            reponse = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0,
            )
            brut = reponse.choices[0].message.content or ""
            try:
                return Facture.model_validate_json(brut)
            except ValidationError as e:
                # On renvoie l'erreur au modèle pour qu'il corrige sa réponse.
                derniere_erreur = e
                messages += [
                    {"role": "assistant", "content": brut},
                    {"role": "user", "content": f"JSON invalide : {e}. Corrige et renvoie uniquement le JSON."},
                ]

        raise ValueError(f"Réponse du modèle invalide après {self.max_essais} essais : {derniere_erreur}")
