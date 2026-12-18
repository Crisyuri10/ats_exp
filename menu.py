"""Menu de navegação do app: um botão ao lado do outro, com a página atual em destaque.

Uso, no topo de cada página: menu.mostrar("painel") ou menu.mostrar("ocorrencias").
Para incluir uma página nova, acrescente uma linha em PAGINAS.
"""
import streamlit as st

# (chave, texto do botão, arquivo da página — caminho a partir da pasta do app.py)
PAGINAS = [
    ("painel", "Painel Drive Expedição", "app.py"),
    ("ocorrencias", "Ocorrências de doca", "pages/anomalia_doca.py"),
    ("ruptura", "Ruptura / Zerados", "pages/ruptura_zerados.py"),
]


def mostrar(atual, atualizado=None):
    st.markdown("""<style>
    .st-key-menu_nav { gap: 8px; margin-bottom: 6px; }
    .st-key-menu_nav button { border-radius: 8px; font-weight: 700; padding: 6px 18px; }
    .st-key-menu_nav button[kind="primary"] { background:#d40511; border-color:#d40511; color:#fff; }
    .st-key-menu_nav button[kind="secondary"] { background:#fff; border:1px solid #c9c9c9; color:#1a1a1a; }
    .st-key-menu_nav button[kind="secondary"]:hover { border-color:#d40511; color:#d40511; }
    </style>""", unsafe_allow_html=True)
    if atualizado:
        st.markdown("""<style>
        .st-key-menu_nav { align-items:center; }
        .st-key-menu_nav { position:relative; }
        .st-key-menu_nav > div:last-child { position:absolute; left:50%; top:50%; transform:translate(-50%,-50%); width:auto; }
        .menu-atual { text-align:center; background:#fff; border-radius:8px; padding:6px 18px; line-height:1.25; white-space:nowrap; }
        .menu-atual .rot { display:block; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:#5b6573; font-weight:700; }
        .menu-atual .dt { display:block; font-size:20px; font-weight:800; font-variant-numeric:tabular-nums; color:#1a1a1a; }
        </style>""", unsafe_allow_html=True)
    with st.container(horizontal=True, key="menu_nav"):
        for chave, texto, arquivo in PAGINAS:
            ativa = chave == atual
            if st.button(texto, key=f"menu_{chave}", type="primary" if ativa else "secondary") and not ativa:
                st.switch_page(arquivo)
        if atualizado:
            st.markdown(f'<div class="menu-atual"><span class="rot">Data última atualização</span><span class="dt">{atualizado:%d/%m/%Y %H:%M}</span></div>', unsafe_allow_html=True)
