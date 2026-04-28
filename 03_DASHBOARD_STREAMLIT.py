"""
DASHBOARD INTERATIVO — AUDITORIA COMPRA DE COMBUSTÍVEL
Grupo Atem | DARC

Uso:
  streamlit run dashboard_auditoria.py

Deploy (Streamlit Cloud):
  1. Push para GitHub
  2. Crie conta em streamlit.io
  3. Conecte GitHub
  4. Deploy automático
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# Page config
st.set_page_config(
    page_title="Auditoria Trading — Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS customizado (cores DARC)
st.markdown("""
<style>
    .main { background-color: #f8f9fa; }
    h1 { color: #1F3864; font-weight: bold; }
    h2 { color: #1F3864; }
    .metric-box { 
        background-color: white; 
        padding: 20px; 
        border-radius: 10px;
        border-left: 4px solid #BF8F00;
    }
</style>
""", unsafe_allow_html=True)

# TITLE
st.title("📊 Auditoria: Compra de Combustível (2026)")
st.markdown("**Grupo Atem | DARC** | Período: Jan-Dez 2026 | Status: Risco MÉDIO")

st.divider()

# Carregar dados
@st.cache_data
def load_data():
    df = pd.read_csv('04_DADOS_COMPRAS_EXEMPLO.csv')
    df['data_compra'] = pd.to_datetime(df['data_compra'])
    df['desvio_%'] = ((df['preco_unitario'] / df['benchmark_platts']) - 1) * 100
    return df

df = load_data()

# ========== SIDEBAR: FILTROS ==========
st.sidebar.header("🔍 FILTROS")

fornecedor_selecionado = st.sidebar.multiselect(
    'Fornecedor',
    options=sorted(df['fornecedor'].unique()),
    default=sorted(df['fornecedor'].unique())
)

data_min = st.sidebar.date_input('Data Inicial', value=df['data_compra'].min())
data_max = st.sidebar.date_input('Data Final', value=df['data_compra'].max())

risco_filter = st.sidebar.multiselect(
    'Tipo de Risco',
    options=['Preço Acima', 'Duplicata', 'SoD Violation', 'OK'],
    default=['Preço Acima', 'Duplicata', 'SoD Violation', 'OK']
)

# Aplicar filtros
df_filtrado = df[
    (df['fornecedor'].isin(fornecedor_selecionado)) &
    (df['data_compra'] >= pd.Timestamp(data_min)) &
    (df['data_compra'] <= pd.Timestamp(data_max))
].copy()

# Classificar risco
def classificar_risco(row):
    if 'DUPLICADO' in row.get('status', ''):
        return 'Duplicata'
    elif row['desvio_%'] > 5:
        return 'Preço Acima'
    elif row['criado_por'] == row['aprovado_por']:
        return 'SoD Violation'
    else:
        return 'OK'

df_filtrado['risco'] = df_filtrado.apply(classificar_risco, axis=1)
df_filtrado = df_filtrado[df_filtrado['risco'].isin(risco_filter)]

# ========== MÉTRICAS ==========
st.markdown("## 📈 MÉTRICAS PRINCIPAIS")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total de Compras", len(df_filtrado), f"de {len(df)}")

with col2:
    valor_total = df_filtrado['valor_total'].sum()
    st.metric("Valor Total", f"R$ {valor_total:,.0f}", f"de R$ {df['valor_total'].sum():,.0f}")

with col3:
    preço_medio = df_filtrado['preco_unitario'].mean()
    st.metric("Preço Médio/L", f"R$ {preço_medio:.2f}")

with col4:
    achados = len(df_filtrado[df_filtrado['risco'] != 'OK'])
    st.metric("Achados", achados, f"{(achados/len(df_filtrado)*100):.1f}% da amostra")

st.divider()

# ========== GRÁFICOS ==========
st.markdown("## 📊 ANÁLISES")

tab1, tab2, tab3, tab4 = st.tabs(["📈 Série Temporal", "🎯 Por Fornecedor", "⚠️ Anomalias", "📋 Tabela Detalhada"])

with tab1:
    st.markdown("### Valor de Compras ao Longo do Tempo")
    compras_por_data = df_filtrado.groupby(df_filtrado['data_compra'].dt.date)['valor_total'].sum().reset_index()
    fig = px.line(
        compras_por_data,
        x='data_compra',
        y='valor_total',
        title='Gasto Diário (R$)',
        markers=True
    )
    fig.update_layout(hovermode='x unified', height=400)
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.markdown("### Distribuição por Fornecedor")
    fornecedor_dist = df_filtrado.groupby('fornecedor').agg({
        'valor_total': 'sum',
        'numero_nf': 'count'
    }).sort_values('valor_total', ascending=False)
    
    fig = px.bar(
        fornecedor_dist.reset_index(),
        x='fornecedor',
        y='valor_total',
        color='numero_nf',
        title='Valor por Fornecedor (com frequência)',
        labels={'valor_total': 'Valor (R$)', 'numero_nf': 'Qtd. Compras'}
    )
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    st.markdown("### Preços vs Benchmark")
    anomalias = df_filtrado[df_filtrado['desvio_%'] > 5].sort_values('desvio_%', ascending=False)
    
    if len(anomalias) > 0:
        fig = px.scatter(
            anomalias,
            x='data_compra',
            y='desvio_%',
            size='valor_total',
            color='fornecedor',
            hover_data=['numero_nf', 'preco_unitario', 'benchmark_platts'],
            title='Preços Acima do Benchmark (desvio > 5%)',
            labels={'desvio_%': 'Desvio (%)', 'valor_total': 'Valor'}
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("✅ Nenhuma anomalia de preço neste período")

with tab4:
    st.markdown("### Tabela Detalhada")
    
    # Colunas a exibir
    cols_exibir = ['numero_nf', 'data_compra', 'fornecedor', 'quantidade', 
                   'preco_unitario', 'benchmark_platts', 'desvio_%', 'valor_total', 'risco']
    
    df_exibir = df_filtrado[cols_exibir].copy()
    df_exibir['data_compra'] = df_exibir['data_compra'].dt.strftime('%d/%m/%Y')
    df_exibir['preco_unitario'] = df_exibir['preco_unitario'].apply(lambda x: f"R$ {x:.2f}")
    df_exibir['benchmark_platts'] = df_exibir['benchmark_platts'].apply(lambda x: f"R$ {x:.2f}")
    df_exibir['desvio_%'] = df_exibir['desvio_%'].apply(lambda x: f"{x:.1f}%")
    df_exibir['valor_total'] = df_exibir['valor_total'].apply(lambda x: f"R$ {x:,.2f}")
    
    st.dataframe(df_exibir, use_container_width=True, height=400)

st.divider()

# ========== RESUMO DE ACHADOS ==========
st.markdown("## ⚠️ RESUMO DE ACHADOS")

achados_summary = df_filtrado['risco'].value_counts()

col1, col2, col3, col4 = st.columns(4)

with col1:
    preço_altos = len(df_filtrado[df_filtrado['desvio_%'] > 5])
    valor_excesso = (df_filtrado[df_filtrado['desvio_%'] > 5]['desvio_%'] / 100 * 
                     df_filtrado[df_filtrado['desvio_%'] > 5]['valor_total']).sum()
    st.metric("Preços Altos", preço_altos, f"Excesso: R$ {valor_excesso:,.0f}")

with col2:
    duplicatas = len(df_filtrado[df_filtrado['risco'] == 'Duplicata'])
    valor_dup = df_filtrado[df_filtrado['risco'] == 'Duplicata']['valor_total'].sum()
    st.metric("Duplicatas", duplicatas, f"Valor: R$ {valor_dup:,.0f}")

with col3:
    sod = len(df_filtrado[df_filtrado['risco'] == 'SoD Violation'])
    st.metric("SoD Violations", sod, f"Usuários: {df_filtrado[df_filtrado['criado_por'] == df_filtrado['aprovado_por']]['criado_por'].nunique()}")

with col4:
    ok = len(df_filtrado[df_filtrado['risco'] == 'OK'])
    pct_ok = (ok / len(df_filtrado) * 100) if len(df_filtrado) > 0 else 0
    st.metric("Status OK", ok, f"{pct_ok:.1f}% de conformidade")

st.divider()

# ========== FOOTER ==========
st.markdown("""
---
**Grupo Atem | DARC | Auditoria Interna**  
Última atualização: {0}  
Contato: Ricardo | ricardo@grupoatem.com
""".format(datetime.now().strftime("%d/%m/%Y %H:%M")))
