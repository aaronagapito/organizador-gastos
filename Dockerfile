# Imagem do Organizador de Gastos: pipeline ETL e dashboard em Streamlit
FROM python:3.13-slim

# Evita arquivos .pyc e mostra os logs na hora
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Instala as dependências primeiro: enquanto o requirements.txt não mudar,
# o Docker reaproveita esta camada e não baixa tudo de novo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia só o que a aplicação precisa (os testes ficam de fora)
COPY organizador organizador
COPY regras regras
COPY dados/exemplo dados/exemplo
COPY dashboard.py .
COPY .streamlit .streamlit

# Roda com um usuário comum, e não como root
RUN useradd --create-home organizador && chown -R organizador:organizador /app/dados
USER organizador

EXPOSE 8501

# O Docker considera o contêiner saudável quando o Streamlit responde
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

# Importa os arquivos da pasta (sem duplicar o que já está no banco) e abre o dashboard
ENV PASTA_IMPORTACAO=dados/exemplo
CMD python -m organizador importar "$PASTA_IMPORTACAO" && \
    streamlit run dashboard.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true
