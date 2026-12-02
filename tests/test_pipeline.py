"""Test de bout en bout sans appel API : le LLM est simulé
à partir des valeurs attendues des factures de démo."""

import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from facture_extractor.export import exporter_excel
from facture_extractor.llm import ExtracteurLLM
from facture_extractor.pdf_reader import lire_pdf
from facture_extractor.pipeline import traiter_dossier
from facture_extractor.schema import Facture

DEMO = Path(__file__).resolve().parent.parent / "factures_demo"


@pytest.fixture
def attendu():
    chemin = DEMO / "attendu.json"
    if not chemin.exists():
        pytest.skip("Lancer d'abord scripts/generer_factures_demo.py")
    return json.loads(chemin.read_text(encoding="utf-8"))


def faux_llm(attendu):
    """Renvoie la bonne réponse en reconnaissant la facture à son numéro."""
    def extraire(contenu):
        if contenu.est_scanne:
            return Facture(**attendu["facture_scannee_garage_martin.pdf"])
        for valeurs in attendu.values():
            if valeurs["numero_facture"] in contenu.texte:
                return Facture(**valeurs)
        raise ValueError("facture inconnue")
    return extraire


def test_pdf_scanne_detecte():
    assert lire_pdf(DEMO / "facture_scannee_garage_martin.pdf").est_scanne
    assert not lire_pdf(DEMO / "FAC_EpicerieVerte_10-2026.pdf").est_scanne


def test_bout_en_bout(attendu, tmp_path):
    resultats = traiter_dossier(DEMO, extraire=faux_llm(attendu), utiliser_cache=False)
    statuts = {r.fichier: r.statut for r in resultats}

    assert len(resultats) == 8
    assert statuts["facture-transports-rapides-TR7781.pdf"] == "À vérifier"  # total faux
    assert statuts["scan_facture_imprimerie_copie.pdf"] == "À vérifier"  # doublon
    assert sum(s == "OK" for s in statuts.values()) == 6

    sortie = tmp_path / "factures.xlsx"
    exporter_excel(resultats, sortie)
    df = pd.read_excel(sortie, sheet_name="Factures")
    assert len(df) == 9  # 8 factures + ligne TOTAL
    assert len(pd.read_excel(sortie, sheet_name="Anomalies")) == 2


def test_llm_reessaie_si_json_invalide(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    ext = ExtracteurLLM(model="test")
    bon = json.dumps(dict(fournisseur="X", numero_facture="1", date_facture="2026-01-01",
                          montant_ht=10, montant_tva=2, montant_ttc=12))
    reponses = iter(['{"fournisseur": "X"}', bon])

    def create(**kwargs):
        msg = SimpleNamespace(content=next(reponses))
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

    monkeypatch.setattr(ext.client.chat.completions, "create", create)
    from facture_extractor.pdf_reader import ContenuPDF
    assert ext.extraire(ContenuPDF(texte="...")).montant_ttc == 12
