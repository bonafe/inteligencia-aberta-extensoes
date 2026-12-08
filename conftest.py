"""Fixtures da suíte das extensões. Roda no processo do portal, com as extensões ligadas por EXTENSOES."""
import pytest


def pytest_collection_modifyitems(config, items):
    from django.apps import apps

    faltando = [a for a in ("ia_gastos", "ia_saude", "ia_localizacao", "ia_plantaterra", "ia_nossotreino") if not apps.is_installed(a)]
    if faltando:
        raise pytest.UsageError(
            f"extensões não ligadas: {', '.join(faltando)}. Rode por scripts/testar.sh (define EXTENSOES).")


@pytest.fixture(autouse=True)
def _limpar_contexto_de_eventos():
    """A correlação dos eventos vive em contextvars: sem limpar, vaza de um teste para o outro."""
    from apps.events.context import limpar

    limpar()
    yield
    limpar()
