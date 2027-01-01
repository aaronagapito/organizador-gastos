"""
Teste do dashboard sem abrir o navegador, com o AppTest do Streamlit.
O dashboard usa um banco SQLite temporário, que começa vazio: por isso
ele deve importar os dados de exemplo sozinho.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).parent.parent


def test_dashboard_abre_com_os_dados_de_exemplo(tmp_path, monkeypatch):
    monkeypatch.chdir(RAIZ)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'dashboard.db'}")

    app = AppTest.from_file(str(RAIZ / "dashboard.py"), default_timeout=60)
    app.run()

    assert not app.exception
    metricas = {metrica.label: metrica.value for metrica in app.metric}
    assert metricas["Receitas"] == "R$ 5.930,00"
    assert metricas["Despesas"] == "R$ 5.796,47"
    assert metricas["Transações"] == "54"
