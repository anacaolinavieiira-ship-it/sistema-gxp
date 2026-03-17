import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, date
import os

# --- CONFIGURAÇÕES INICIAIS ---
st.set_page_config(page_title="Gestão GxP Ultra v3", layout="wide")

if not os.path.exists("anexos"):
    os.makedirs("anexos")

# --- BANCO DE DADOS ---
def init_db():
    conn = sqlite3.connect('gestao_ativos_v3.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS equipamentos 
                 (tag TEXT PRIMARY KEY, nome TEXT, serie TEXT, modelo TEXT, fabricante TEXT, 
                  localizacao TEXT, status TEXT, criticidade TEXT, sop TEXT, 
                  docs_ciclo_vida TEXT, rev_periodica_aplicavel TEXT, rev_periodica_prox TEXT, 
                  rev_periodica_id TEXT, calib_aplicavel TEXT, maint_aplicavel TEXT,
                  proxima_calib TEXT, proxima_maint TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS historico 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, tag TEXT, data_registro TEXT, data_execucao TEXT, 
                  usuario TEXT, tipo TEXT, empresa TEXT, descricao TEXT, resultado TEXT, certificado_nome TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS usuarios (username TEXT PRIMARY KEY, password TEXT)''')
    c.execute("INSERT OR IGNORE INTO usuarios VALUES ('admin', 'admin123')")
    conn.commit()
    conn.close()

init_db()

# --- FUNÇÕES AUXILIARES ---
def buscar_usuarios():
    conn = sqlite3.connect('gestao_ativos_v3.db')
    df = pd.read_sql_query("SELECT * FROM usuarios", conn)
    conn.close()
    return dict(zip(df['username'], df['password']))

def validar_senha(user, password):
    users = buscar_usuarios()
    return users.get(user) == password

def calcular_status(data_str, aplicavel):
    if aplicavel == "Não" or data_str == "N/A" or not data_str:
        return "⚪ N/A"
    try:
        hoje = date.today()
        dt = datetime.strptime(data_str, '%Y-%m-%d').date()
        if dt < hoje: return "🔴 VENCIDO"
        if (dt - hoje).days <= 30: return "🟡 ALERTA"
        return "🟢 EM DIA"
    except:
        return "⚪ N/A"

# --- INTERFACE LATERAL ---
st.sidebar.title("🔐 Acesso GxP")
user_input = st.sidebar.selectbox("Usuário", list(buscar_usuarios().keys()))
password_input = st.sidebar.text_input("Senha", type="password")

menu = ["🏠 Dashboard Geral", "📋 Dashboard Inventário", "🏗️ Cadastro & Edição", "🔧 Manutenção & Calibração", "📜 Audit Trail", "👤 Usuários"]
escolha = st.sidebar.radio("Navegação", menu)

# --- 1. DASHBOARD GERAL ---
if escolha == "🏠 Dashboard Geral":
    st.title("🏠 Painel de Controle de Prazos")
    conn = sqlite3.connect('gestao_ativos_v3.db')
    df = pd.read_sql_query("SELECT * FROM equipamentos", conn)
    conn.close()

    if not df.empty:
        # Aplicar lógica de status
        df['Status Calib'] = df.apply(lambda x: calcular_status(x['proxima_calib'], x['calib_aplicavel']), axis=1)
        df['Status Maint'] = df.apply(lambda x: calcular_status(x['proxima_maint'], x['maint_aplicavel']), axis=1)
        df['Status Revisão'] = df.apply(lambda x: calcular_status(x['rev_periodica_prox'], x['rev_periodica_aplicavel']), axis=1)

        c1, c2, c3 = st.columns(3)
        c1.metric("Calibrações Vencidas", len(df[df['Status Calib'] == "🔴 VENCIDO"]))
        c2.metric("Manutenções Vencidas", len(df[df['Status Maint'] == "🔴 VENCIDO"]))
        c3.metric("Revisões Vencidas", len(df[df['Status Revisão'] == "🔴 VENCIDO"]))

        st.subheader("Situação Detalhada dos Ativos")
        st.dataframe(df[['tag', 'nome', 'Status Calib', 'Status Maint', 'Status Revisão', 'status', 'criticidade']], use_container_width=True)
    else:
        st.info("Nenhum dado para exibir.")

# --- 2. DASHBOARD INVENTÁRIO ---
elif escolha == "📋 Dashboard Inventário":
    st.title("📋 Inventário e Localização")
    conn = sqlite3.connect('gestao_ativos_v3.db')
    df = pd.read_sql_query("SELECT * FROM equipamentos", conn)
    conn.close()
    if not df.empty:
        st.bar_chart(df['localizacao'].value_counts())
        st.dataframe(df, use_container_width=True)

# --- 3. CADASTRO & EDIÇÃO ---
elif escolha == "🏗️ Cadastro & Edição":
    st.title("🏗️ Gestão de Ativos")
    
    conn = sqlite3.connect('gestao_ativos_v3.db')
    lista_tags = [t[0] for t in conn.cursor().execute("SELECT tag FROM equipamentos").fetchall()]
    conn.close()

    modo_edicao = st.checkbox("🔄 MODO EDIÇÃO (Selecione para alterar equipamento existente)")
    
    dados_atuais = {}
    tag_para_salvar = ""

    if modo_edicao and lista_tags:
        tag_para_salvar = st.selectbox("Escolha o TAG para editar", lista_tags)
        conn = sqlite3.connect('gestao_ativos_v3.db')
        dados_atuais = pd.read_sql_query(f"SELECT * FROM equipamentos WHERE tag='{tag_para_salvar}'", conn).iloc[0].to_dict()
        conn.close()
    else:
        tag_para_salvar = st.text_input("TAG do Equipamento *")

    with st.form("form_ativo"):
        c1, c2, c3 = st.columns(3)
        nome = c1.text_input("Nome *", value=dados_atuais.get('nome', ''))
        modelo = c2.text_input("Modelo *", value=dados_atuais.get('modelo', ''))
        serie = c3.text_input("Série", value=dados_atuais.get('serie', ''))
        loc = c1.text_input("Localização *", value=dados_atuais.get('localizacao', ''))
        crit = c2.selectbox("Criticidade", ["Não Crítico", "Crítico", "Altamente Crítico"], index=0)
        docs_vida = st.text_area("Documentos Ciclo de Vida", value=dados_atuais.get('docs_ciclo_vida', ''))
        
        st.divider()
        col_rev1, col_rev2, col_rev3 = st.columns(3)
        rev_app = col_rev1.selectbox("Revisão Periódica Aplicável?", ["Sim", "Não"], index=0 if dados_atuais.get('rev_periodica_aplicavel') == "Sim" else 1)
        rev_data = col_rev2.date_input("Próxima Revisão")
        rev_id = col_rev3.text_input("ID da Revisão", value=dados_atuais.get('rev_periodica_id', ''))
        
        calib_app = st.selectbox("Calibração Aplicável?", ["Sim", "Não"], index=0 if dados_atuais.get('calib_aplicavel') == "Sim" else 1)
        maint_app = st.selectbox("Manutenção Aplicável?", ["Sim", "Não"], index=0 if dados_atuais.get('maint_aplicavel') == "Sim" else 1)

        if st.form_submit_button("SALVAR ALTERAÇÕES / CADASTRO"):
            if not validar_senha(user_input, password_input):
                st.error("Senha inválida!")
            else:
                conn = sqlite3.connect('gestao_ativos_v3.db')
                c = conn.cursor()
                # Query para Inserir ou Substituir (Upsert)
                sql = '''INSERT OR REPLACE INTO equipamentos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)'''
                c.execute(sql, (tag_para_salvar, nome, serie, modelo, "", loc, "Ativo", crit, "", docs_vida, rev_app, str(rev_data), rev_id, calib_app, maint_app, "N/A", "N/A"))
                
                tipo_log = "EDIÇÃO" if modo_edicao else "CADASTRO"
                c.execute("INSERT INTO historico (tag, data_registro, usuario, tipo, descricao) VALUES (?,?,?,?,?)",
                          (tag_para_salvar, datetime.now().strftime("%d/%m/%Y %H:%M"), user_input, tipo_log, f"Ativo atualizado: {nome}"))
                conn.commit()
                conn.close()
                st.success(f"Equipamento {tag_para_salvar} salvo com sucesso!")

# --- 4. MANUTENÇÃO & CALIBRAÇÃO ---
elif escolha == "🔧 Manutenção & Calibração":
    st.title("🔧 Registro de Execução")
    conn = sqlite3.connect('gestao_ativos_v3.db')
    tags = [t[0] for t in conn.cursor().execute("SELECT tag FROM equipamentos").fetchall()]
    conn.close()

    if tags:
        tag_sel = st.selectbox("Equipamento", tags)
        tipo = st.radio("Tipo", ["Calibração", "Manutenção"])
        
        with st.form("form_tec"):
            c1, c2 = st.columns(2)
            data_exe = c1.date_input("Data da Execução")
            empresa = c2.text_input("Empresa Responsável")
            m_tipo = st.selectbox("Subtipo", ["Preventiva", "Corretiva", "Calibração Externa", "Calibração Interna"])
            desc = st.text_area("Relatório / Peças")
            res = st.selectbox("Resultado", ["Aprovado", "Reprovado", "Ajustado"])
            prox = st.date_input("Agendar Próxima")
            arquivo = st.file_uploader("Upload de Certificado (PDF/JPG)")

            if st.form_submit_button("ASSINAR E SALVAR"):
                if validar_senha(user_input, password_input):
                    nome_arq = "N/A"
                    if arquivo:
                        nome_arq = f"{tag_sel}_{datetime.now().strftime('%Y%m%d')}_{arquivo.name}"
                        with open(os.path.join("anexos", nome_arq), "wb") as f:
                            f.write(arquivo.getbuffer())

                    conn = sqlite3.connect('gestao_ativos_v3.db')
                    c = conn.cursor()
                    col = "proxima_calib" if tipo == "Calibração" else "proxima_maint"
                    c.execute(f"UPDATE equipamentos SET {col} = ? WHERE tag = ?", (str(prox), tag_sel))
                    c.execute("INSERT INTO historico (tag, data_registro, data_execucao, usuario, tipo, empresa, descricao, resultado, certificado_nome) VALUES (?,?,?,?,?,?,?,?,?)",
                              (tag_sel, datetime.now().strftime("%d/%m/%Y %H:%M"), str(data_exe), user_input, f"{tipo}-{m_tipo}", empresa, desc, res, nome_arq))
                    conn.commit()
                    conn.close()
                    st.success("Registro concluído!")
                else: st.error("Senha inválida")

# --- 5. AUDIT TRAIL ---
elif escolha == "📜 Audit Trail":
    st.title("📜 Rastreabilidade Completa")
    conn = sqlite3.connect('gestao_ativos_v3.db')
    df = pd.read_sql_query("SELECT * FROM historico", conn)
    conn.close()
    
    # Adicionar link para ver se tem anexo
    st.dataframe(df, use_container_width=True)
    st.info("💡 Os arquivos anexos estão salvos na pasta 'anexos' com o nome indicado na última coluna.")

# --- 6. USUÁRIOS ---
elif escolha == "👤 Usuários":
    st.title("👤 Cadastro de Pessoal")
    if user_input == "admin":
        with st.form("f_user"):
            u = st.text_input("Novo Usuário")
            p = st.text_input("Senha", type="password")
            if st.form_submit_button("Criar"):
                conn = sqlite3.connect('gestao_ativos_v3.db')
                conn.cursor().execute("INSERT INTO usuarios VALUES (?,?)", (u, p))
                conn.commit()
                conn.close()
                st.success("Criado!")
    else: st.error("Apenas admin")