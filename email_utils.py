import os
import re
import smtplib
import ssl
from email.message import EmailMessage

import streamlit as st

EMAIL_DESTINO = "suportealm2@gmail.com"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORTA = 465  # SSL


class EmailNaoConfigurado(Exception):
    pass


def _credenciais() -> tuple[str, str]:
    """Lê remetente e senha de app do st.secrets ([email]) ou de variáveis de ambiente."""
    remetente = senha = ""
    try:
        remetente = st.secrets["email"]["remetente"]
        senha = st.secrets["email"]["senha_app"]
    except Exception:
        pass
    remetente = remetente or os.getenv("EMAIL_REMETENTE", "")
    senha = senha or os.getenv("EMAIL_SENHA_APP", "")
    if not remetente or not senha:
        raise EmailNaoConfigurado("Envio de e-mail não configurado no servidor.")
    return remetente, senha.replace(" ", "")


def _limpar_linha(texto: str) -> str:
    """Remove quebras de linha para evitar injeção de cabeçalho de e-mail."""
    return re.sub(r"[\r\n]+", " ", texto or "").strip()


def enviar_solicitacao_implantacao(dados: dict) -> None:
    remetente, senha = _credenciais()

    empresa = _limpar_linha(dados["empresa"])
    email_contato = _limpar_linha(dados["email"])

    corpo = (
        "Nova solicitação de implantação - OBRACONTROL\n"
        "=============================================\n\n"
        f"Empresa:               {empresa}\n"
        f"CNPJ:                  {_limpar_linha(dados['cnpj'])}\n"
        f"Responsável (Master):  {_limpar_linha(dados['responsavel'])}\n"
        f"E-mail:                {email_contato}\n"
        f"Telefone/WhatsApp:     {_limpar_linha(dados['telefone'])}\n"
        f"Cidade/UF:             {_limpar_linha(dados['cidade'])}\n"
        f"Qtd. de obras:         {dados['qtd_obras']}\n"
        f"Qtd. de almoxarifes:   {dados['qtd_almoxarifes']}\n\n"
        f"Observações:\n{(dados.get('observacoes') or '-').strip()}\n"
    )

    msg = EmailMessage()
    msg["Subject"] = f"Solicitação de Implantação - {empresa}"
    msg["From"] = remetente
    msg["To"] = EMAIL_DESTINO
    msg["Reply-To"] = email_contato  # responder no Gmail já vai para o cliente
    msg.set_content(corpo)

    contexto = ssl.create_default_context()
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORTA, context=contexto, timeout=20) as servidor:
        servidor.login(remetente, senha)
        servidor.send_message(msg)
