import streamlit as st
import pandas as pd
import requests
import plotly.express as px
from datetime import datetime
import io
import time

# ==================== CONFIGURACIÓN DE LA PÁGINA ====================
st.set_page_config(
    page_title="Análisis Contrataciones Públicas Ecuador - OCDS",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado
st.markdown("""
<style>
    .main { background-color: #f8f9fa; }
    .stButton>button {
        width: 100%;
        background-color: #ef4444;
        color: white;
        font-weight: bold;
        padding: 12px;
        border-radius: 8px;
    }
    .stButton>button:hover { background-color: #dc2626; }
    div[data-testid="metric-container"] {
        background-color: white;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

# ==================== INFORMACIÓN DEL ESTUDIANTE ====================
ESTUDIANTE_INFO = {
    "nombre": "Kenny Valdivieso",
    "curso": "M6A",
    "carrera": "TSU Desarrollo de Software",
    "materia": "Inteligencia Artificial"
}

# ==================== API OCDS ====================
API_SEARCH = "https://datosabiertos.compraspublicas.gob.ec/PLATAFORMA/api/search_ocds"
API_RECORD = "https://datosabiertos.compraspublicas.gob.ec/PLATAFORMA/api/record"

# ==================== FUNCIONES ====================

@st.cache_data(ttl=3600)
def fetch_data_from_api(year, search_term="servicios", buyer="", supplier=""):
    """Obtiene todos los datos de un año, paginando automáticamente"""
    all_data = []
    page = 1
    while True:
        params = {
            "year": year,
            "search": search_term if len(search_term)>=3 else "servicios",
            "page": page
        }
        if buyer: params["buyer"] = buyer
        if supplier: params["supplier"] = supplier
        try:
            resp = requests.get(API_SEARCH, params=params, timeout=30)
            resp.raise_for_status()
            data_json = resp.json()
            data_page = data_json.get("data", [])
            if not data_page: break
            all_data.extend(data_page)
            if page >= data_json.get("pages", 1): break
            page += 1
        except requests.exceptions.RequestException as e:
            st.error(f"Error de conexión: {e}")
            break
        time.sleep(0.3)
    return all_data

def normalize_api_data(raw_data):
    """Normaliza la respuesta de la API a DataFrame con columnas útiles"""
    if not raw_data: return pd.DataFrame()
    df = pd.DataFrame(raw_data)
    df['total_estimado'] = df['internal_type'].apply(estimate_amount)
    df['contracts'] = 1
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df['month'] = df['date'].dt.month_name()
        df['month_num'] = df['date'].dt.month
    if 'buyerName' in df.columns:
        df['province'] = df['buyerName'].apply(extract_province)
    return df

def estimate_amount(contract_type):
    mapping = {
        "Licitación": 800000,
        "Menor Cuantía": 80000,
        "Subasta": 150000,
        "Catálogo": 40000,
        "Ínfima": 15000
    }
    base = 50000
    for key, val in mapping.items():
        if key in str(contract_type):
            base = val
            break
    return base

def extract_province(buyer_name):
    provinces = ['Pichincha', 'Guayas', 'Azuay', 'Manabí', 'Los Ríos', 'Tungurahua', 
                 'El Oro', 'Imbabura', 'Chimborazo', 'Loja', 'Esmeraldas']
    for province in provinces:
        if province.upper() in str(buyer_name).upper():
            return province
    return 'Pichincha'

def fetch_by_ocid(ocid):
    """Consulta un proceso específico por OCID"""
    try:
        resp = requests.get(API_RECORD, params={"ocid": ocid}, timeout=20)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Error al obtener OCID {ocid}: {e}")
        return None

# ==================== SIDEBAR ====================
st.sidebar.title("🔍 Filtros de Consulta")
search_term = st.sidebar.text_input("🔎 Palabra Clave:", value="servicios")
buyer_filter = st.sidebar.text_input("🏢 Comprador (opcional):", "")
supplier_filter = st.sidebar.text_input("👤 Proveedor (opcional):", "")
todos_anios = st.sidebar.checkbox("📅 Analizar todos los años (2015-2025)", value=False)

anio = 2020
if not todos_anios:
    anio = st.sidebar.selectbox("📅 Año:", options=list(range(2015, datetime.now().year+1)), index=5)

st.sidebar.markdown("---")
provincia_filter = st.sidebar.selectbox("🌍 Provincia:", options=["Todas","Pichincha","Guayas","Azuay","Manabí","Los Ríos","Tungurahua","El Oro","Imbabura","Chimborazo","Loja"])
tipo_filter = st.sidebar.selectbox("📋 Tipo de Contratación:", options=["Todos","Licitación","Menor Cuantía","Ínfima Cuantía","Subasta Inversa","Catálogo Electrónico"])
consultar = st.sidebar.button("🔄 Consultar Datos", type="primary")

# ==================== MAIN CONTENT ====================
st.markdown(f"""
<div style='background-color: white; padding: 20px; border-radius: 10px; border-left:5px solid #3b82f6'>
    <h1 style='margin:0'>📊 Proyecto: Análisis de Datos con Python</h1>
    <p style='color:#f59e0b'>⚠️ Completa la práctica - API OCDS Ecuador</p>
</div>
""", unsafe_allow_html=True)

col1, col2, col3, col4 = st.columns(4)
with col1: st.markdown(f"**Nombre:** {ESTUDIANTE_INFO['nombre']}")
with col2: st.markdown(f"**Curso:** {ESTUDIANTE_INFO['curso']}")
with col3: st.markdown(f"**Carrera:** {ESTUDIANTE_INFO['carrera']}")
with col4: st.markdown(f"**Materia:** {ESTUDIANTE_INFO['materia']}")
st.markdown("---")

# ==================== CARGA DE DATOS ====================
if consultar or 'df_data' in st.session_state:
    all_data = []
    if consultar:
        with st.spinner("🔄 Cargando datos desde la API..."):
            years = list(range(2015, datetime.now().year+1)) if todos_anios else [anio]
            progress_bar = st.progress(0)
            for idx, y in enumerate(years):
                st.info(f"Cargando año {y} ({idx+1}/{len(years)})")
                data_year = fetch_data_from_api(y, search_term, buyer_filter, supplier_filter)
                if data_year: all_data.extend(data_year)
                progress_bar.progress((idx+1)/len(years))
            progress_bar.empty()
            df_combined = normalize_api_data(all_data)
            st.session_state['df_data'] = df_combined
            st.success(f"✅ {len(df_combined)} registros cargados!")
    
    df = st.session_state['df_data'].copy()

    # ==================== FILTROS VISUALIZACIÓN ====================
    if provincia_filter != "Todas":
        df = df[df['province'].str.contains(provincia_filter, case=False, na=False)]
    if tipo_filter != "Todos":
        df = df[df['internal_type'].str.contains(tipo_filter, case=False, na=False)]
    
    if df.empty:
        st.warning("⚠️ No hay datos con los filtros seleccionados")
        st.stop()
    
    # ==================== KPIs ====================
    st.markdown("### 📊 Indicadores Principales")
    col1, col2, col3, col4 = st.columns(4)
    with col1: st.metric("Total Registros", f"{len(df):,}")
    with col2: st.metric("Monto Total Estimado", f"${df['total_estimado'].sum():,.0f}")
    with col3: st.metric("Promedio por Contrato", f"${df['total_estimado'].mean():,.0f}")
    with col4: st.metric("Total Contratos", f"{df['contracts'].sum():,}")

    # ==================== DESCARGA CSV ====================
    st.markdown("### 💾 Exportación de Datos")
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False, encoding='utf-8-sig')
    st.download_button("📥 Descargar CSV", data=csv_buffer.getvalue(), file_name=f"contrataciones_{datetime.now().strftime('%Y%m%d')}.csv")

    # ==================== GRÁFICOS ====================
    st.markdown("## 📈 Visualizaciones y Análisis")
    
    if 'internal_type' in df.columns and 'total_estimado' in df.columns:
        df_type = df.groupby('internal_type')['total_estimado'].sum().reset_index()
        fig1 = px.bar(df_type, x='internal_type', y='total_estimado', color='total_estimado', color_continuous_scale='Blues',
                      labels={'internal_type':'Tipo','total_estimado':'Monto Total USD'}, title="Montos por Tipo de Contratación")
        st.plotly_chart(fig1, use_container_width=True)
    
    if 'month' in df.columns and 'total_estimado' in df.columns:
        month_order = ['January','February','March','April','May','June','July','August','September','October','November','December']
        df_monthly = df.groupby('month')['total_estimado'].sum().reset_index()
        df_monthly['month'] = pd.Categorical(df_monthly['month'], categories=month_order, ordered=True)
        df_monthly = df_monthly.sort_values('month')
        fig2 = px.line(df_monthly, x='month', y='total_estimado', markers=True, title="Evolución Mensual Montos")
        st.plotly_chart(fig2, use_container_width=True)
    
    if 'internal_type' in df.columns and 'contracts' in df.columns:
        df_contracts = df.groupby('internal_type')['contracts'].sum().reset_index()
        fig3 = px.pie(df_contracts, values='contracts', names='internal_type', title="Proporción de Contratos por Tipo")
        st.plotly_chart(fig3, use_container_width=True)
    
    st.markdown("## 📋 Muestra de Datos Cargados")
    st.dataframe(df.head(50), use_container_width=True, height=400)
    st.caption(f"Mostrando 50 de {len(df):,} registros totales")

else:
    st.info("👈 Selecciona los filtros y presiona 'Consultar Datos' para comenzar")

# ==================== FOOTER ====================
st.markdown("---")
st.markdown("<div style='text-align:center; color:#6b7280; font-size:12px'>Guía Práctica 1 - Análisis de Datos con Python | Instituto Tecnológico del Azuay<br>API: datosabiertos.compraspublicas.gob.ec</div>", unsafe_allow_html=True)
