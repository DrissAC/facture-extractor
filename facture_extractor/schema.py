"""Modèle de données d'une facture extraite."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Facture(BaseModel):
    """Champs extraits d'une facture par le LLM."""

    fournisseur: str = Field(description="Raison sociale de l'émetteur de la facture")
    siret: str | None = Field(None, description="SIRET ou SIREN de l'émetteur, chiffres uniquement")
    numero_facture: str = Field(description="Numéro ou référence de la facture")
    date_facture: str = Field(description="Date d'émission au format AAAA-MM-JJ")
    date_echeance: str | None = Field(None, description="Date d'échéance au format AAAA-MM-JJ")
    montant_ht: float = Field(description="Total hors taxes")
    montant_tva: float = Field(description="Montant total de la TVA (0 si exonéré)")
    montant_ttc: float = Field(description="Total toutes taxes comprises / net à payer")
    taux_tva: float | None = Field(None, description="Taux de TVA principal en %, ex. 20")
    devise: str = Field("EUR", description="Code devise ISO, ex. EUR")


class ResultatFacture(BaseModel):
    """Une facture extraite + le résultat des contrôles."""

    fichier: str
    facture: Facture | None = None
    statut: str = "OK"  # OK | À vérifier | Erreur
    remarques: list[str] = Field(default_factory=list)
    source: str = "texte"  # texte | image (PDF scanné)
