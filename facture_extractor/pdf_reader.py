"""Lecture des PDF : texte natif, ou images si le PDF est scanné."""

from __future__ import annotations

import base64
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

# En dessous de ce nombre de caractères, on considère le PDF comme scanné.
MIN_TEXT_CHARS = 50
MAX_PAGES = 3  # une facture tient rarement sur plus de pages


@dataclass
class ContenuPDF:
    texte: str = ""
    images_b64: list[str] = field(default_factory=list)

    @property
    def est_scanne(self) -> bool:
        return not self.texte


def lire_pdf(chemin: Path) -> ContenuPDF:
    """Extrait le texte d'un PDF ; à défaut, rend les pages en PNG (base64)."""
    with pdfplumber.open(chemin) as pdf:
        pages = pdf.pages[:MAX_PAGES]
        texte = "\n\n".join((p.extract_text(layout=True) or "") for p in pages).strip()

        if len(texte) >= MIN_TEXT_CHARS:
            return ContenuPDF(texte=_compacter(texte))

        # PDF scanné : on envoie les pages en image au modèle (vision).
        images = []
        for page in pages:
            img = page.to_image(resolution=150).original
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            images.append(base64.b64encode(buf.getvalue()).decode())
        return ContenuPDF(images_b64=images)


def _compacter(texte: str) -> str:
    """Retire les espaces superflus de la mise en page (moins de tokens envoyés)."""
    lignes = [re.sub(r" {3,}", "   ", l.strip()) for l in texte.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lignes)).strip()
