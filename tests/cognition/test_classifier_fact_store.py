# tests/cognition/test_classifier_fact_store.py
#
# Sprint 77, tronçon 02 : « retiens X » → FACT_STORE, fait extrait tel quel.

import pytest

from cognition.cognitive_classifier import classify_operation, detect_fact_store, extract_fact
from cognition.cognitive_context import CognitiveOperation


@pytest.mark.parametrize("message, fact", [
    ("code de l'échiquier grenoblois 8426, retiens le.", "code de l'échiquier grenoblois 8426"),
    ("retiens que la perceuse est dans le carton 162", "la perceuse est dans le carton 162"),
    ("mémorise : rdv dentiste le 12", "rdv dentiste le 12"),
    ("note bien que le portail fait 3 m", "le portail fait 3 m"),
    ("souviens-toi que Jonas joue le mardi", "Jonas joue le mardi"),
    ("retiens ça", ""),
])
def test_fact_store_positive(message, fact):
    assert detect_fact_store(message)
    assert extract_fact(message) == fact


@pytest.mark.parametrize("message", [
    "tu te souviens du code ?",
    "tu retiens quoi ?",
    "je retiens que c'est cher",
    '[White "Nico"]\n[Black "Jonas"]\n\n1. e4 e5',
])
def test_fact_store_negative(message):
    assert not detect_fact_store(message)


def test_classify_fact_store_without_llm():
    assert (classify_operation("code de l'échiquier grenoblois 8426, retiens le.")
            == CognitiveOperation.FACT_STORE)
