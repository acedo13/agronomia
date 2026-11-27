


"""
AgroDiag Palta & Cítricos - Sistema experto fitosanitario (UNJFSC · Sistemas Inteligentes)
Ejecutar:  streamlit run app_pro.py      (foto con IA: API key de Groq en GROQ_API_KEY o en la pestaña)
Fuentes: SENASA, INIA/Plantwise, UNALM, Portal Frutícola (2017, 2026), ICA, tesis Ica/Piura.
AVISO: apoyo a la decisión. Productos y dosis deben validarse con un ingeniero agrónomo y la
etiqueta registrada en SENASA.
"""
import base64, json, os, re, sqlite3
from datetime import date, datetime
import pandas as pd
import streamlit as st

# >>> API key de Groq: se usa automáticamente. Para cambiarla, edita SOLO esta línea.
# (No subas este archivo a GitHub ni lo compartas públicamente con la clave puesta.)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# ======================= BASE DE CONOCIMIENTO =======================
GRUPOS = {
    "🍃 Hojas": {"clorosis": "Clorosis (amarillamiento)", "defoliacion": "Defoliación progresiva",
        "hojas_pequenas": "Hojas pequeñas y brotes pobres", "manchas_necroticas": "Manchas necróticas en hojas/frutos",
        "necrosis_bordes": "Necrosis en bordes de hojas", "bronceado": "Bronceado/tostado/plateado de hojas",
        "galerias_hojas": "Galerías plateadas en hojas jóvenes", "fumagina": "Hollín negro sobre hojas/frutos",
        "moteado_asimetrico": "Moteado amarillo asimétrico en hojas"},
    "🪵 Tronco, ramas y raíces": {"cancros": "Cancros en tronco/ramas", "exudado_blanquecino": "Exudados blanquecinos",
        "goma_tronco": "Goma en el tronco", "muerte_regresiva": "Muerte regresiva de ramas",
        "raices_podridas": "Raíces podridas / negras / sin raicillas"},
    "🥑 Frutos y planta": {"marchitez": "Marchitez general", "caida_frutos": "Caída de frutos",
        "pudricion_pedunculo": "Pudrición desde el pedúnculo", "cicatrices_fruto": "Cicatrices/bronceado en la cáscara",
        "picaduras_fruto": "Picaduras o larvas en el fruto", "costras_verrugosas": "Costras o verrugas corchosas",
        "frutos_deformes": "Frutos pequeños/deformes/redondeados"},
    "🐛 Plagas y ambiente": {"presencia_acaros": "Presencia de ácaros", "insectos_blancos": "Mosca blanca / queresas / algodonosos",
        "psilido": "Psílido (Diaphorina citri) observado", "alta_humedad": "Alta humedad / lluvias",
        "mal_drenaje": "Suelo mal drenado / exceso de riego"},
}
SINTOMAS = {k: v for g in GRUPOS.values() for k, v in g.items()}
P, C = "palta", "citrico"

# sintomas: peso (suma 1) | cf: certeza máxima | excluye: contradicen | alerta: acción obligatoria
DX = [
 dict(id="D01", nombre="Tristeza del palto (Phytophthora cinnamomi)", cultivos={P}, cf=.92,
  sintomas={"raices_podridas": .25, "marchitez": .20, "defoliacion": .15, "clorosis": .15, "hojas_pequenas": .10, "mal_drenaje": .15},
  desc="Hongo de suelo, la enfermedad más destructiva del palto. Pudre las raíces finas; el follaje se amarillea, se marchita y cae. Favorecida por suelos arcillosos, mal drenados y riego excesivo.",
  manejo=["Mejorar drenaje (camellones) y medir el riego", "Usar patrones tolerantes (p. ej. Duke 7) y no dañar raíces al abonar o deshierbar",
          "Trichoderma con materia orgánica descompuesta (suelo supresivo)", "Fosetil-Al o mefenoxam rotando modos de acción"],
  fuente="SENASA; INIA-Plantwise (2018); UNALM-Chavimochic (2021); Portal Frutícola (2026)"),
 dict(id="D02", nombre="Antracnosis (Colletotrichum gloeosporioides)", cultivos={P, C}, cf=.88,
  sintomas={"manchas_necroticas": .35, "pudricion_pedunculo": .25, "alta_humedad": .20, "caida_frutos": .20},
  desc="Manchas necróticas en hojas y frutos y pudrición de frutos, frecuente en poscosecha. Se favorece con humedad alta y lluvias.",
  manejo=["Fungicidas cúpricos o estrobirulinas rotando modos de acción", "Poda sanitaria y ventilación de copa", "Retirar frutos afectados; cuidar el manejo poscosecha"],
  fuente="Portal Frutícola (2026); Montoya (2021); ICA Colombia (cítricos)"),
 dict(id="D03", nombre="Muerte regresiva, cancros y pudrición peduncular (Lasiodiplodia theobromae)", cultivos={P, C}, cf=.88,
  sintomas={"cancros": .30, "muerte_regresiva": .25, "pudricion_pedunculo": .20, "exudado_blanquecino": .15, "marchitez": .10},
  desc="Hongo oportunista de heridas (poda, injerto, estrés). Causa cancros, muerte regresiva y pudrición del fruto desde el pedúnculo. Principal causa de muerte post-plantación en Hass si obstruye la unión del injerto.",
  manejo=["Podar y retirar el material afectado; proteger cortes y heridas de injerto", "Reducir estrés hídrico y nutricional",
          "Bioproductos inductores de resistencia (en investigación UNALM)", "Pocos ingredientes activos eficaces: rotar para evitar resistencia"],
  fuente="Chávez & Aragón (Ica, 2024); Llanos & Apaza (UNALM); Alama et al. (Piura, 2006)"),
 dict(id="D04", nombre="Arañita roja (Oligonychus yothersi / punicae)", cultivos={P}, cf=.90,
  sintomas={"presencia_acaros": .40, "bronceado": .40, "defoliacion": .20},
  desc="Ácaros que raspan y succionan el haz de las hojas: tostado, pérdida de clorofila y caída de hojas en ataques fuertes.",
  manejo=["Monitoreo de hojas por muestreo", "Aceites agrícolas y acaricidas selectivos rotando", "Cuidar enemigos naturales (ácaros depredadores)"],
  fuente="Cáritas/Portal Frutícola (2017); Portal Frutícola (2026)"),
 dict(id="D05", nombre="Trips del palto (Heliothrips haemorrhoidalis)", cultivos={P}, cf=.80,
  sintomas={"cicatrices_fruto": .60, "bronceado": .25, "caida_frutos": .15},
  desc="Raspado de frutos recién cuajados que deja cicatrices marrón-plateadas en la cáscara y baja la calidad exportable.",
  manejo=["Monitoreo desde floración y cuajado", "Spinosad o tiametoxam en floración (según guía; verificar registro vigente)", "Control biológico"],
  fuente="Cáritas/Portal Frutícola (2017); Portal Frutícola (2026)"),
 dict(id="D06", nombre="Roña del palto (Sphaceloma perseae)", cultivos={P}, cf=.78,
  sintomas={"costras_verrugosas": .60, "manchas_necroticas": .20, "alta_humedad": .20},
  desc="Lesiones corchosas en frutos, hojas y brotes, favorecida por humedad.",
  manejo=["Cobre o estrobirulinas rotando", "Poda sanitaria y aireación"], fuente="Portal Frutícola (2026)"),
 dict(id="D07", nombre="Deficiencia de boro", cultivos={P}, cf=.70,
  sintomas={"frutos_deformes": .60, "hojas_pequenas": .20, "cancros": .20},
  desc="Desorden común en palto: frutos pequeños, redondeados o deformes; en casos severos brotes con lesiones corchosas y cancros.",
  manejo=["Confirmar con análisis foliar y de suelo", "Corregir con boro según análisis (sin sobredosis: es tóxico)"], fuente="Cáritas/Portal Frutícola (2017)"),
 dict(id="D08", nombre="Estrés salino (quemadura de bordes)", cultivos={P}, cf=.75,
  sintomas={"necrosis_bordes": .60, "clorosis": .20, "defoliacion": .20}, excluye={"cancros", "raices_podridas"},
  desc="El palto es sensible a sales (cloruros/sodio): necrosis en bordes de hojas y caída.",
  manejo=["Analizar conductividad eléctrica del agua y suelo", "Riegos de lavado (lixiviación)", "Evitar fertilizantes con cloruros"],
  fuente="Criterio técnico general (validar con análisis de agua y suelo)"),
 dict(id="D09", nombre="Gomosis de los cítricos (Phytophthora spp.)", cultivos={C}, cf=.85,
  sintomas={"goma_tronco": .45, "cancros": .15, "clorosis": .10, "marchitez": .10, "mal_drenaje": .20}, excluye={"galerias_hojas"},
  desc="Exudado de goma y lesiones en la base del tronco; favorecida por humedad y agua en contacto con el cuello.",
  manejo=["Raspar la lesión y aplicar fungicida cúprico", "Evitar que el riego moje el tronco", "Mejorar drenaje"],
  fuente="ICA Colombia (manejo fitosanitario de cítricos); estudios en Chanchamayo"),
 dict(id="D10", nombre="Minador de la hoja de los cítricos (Phyllocnistis citrella)", cultivos={C}, cf=.85,
  sintomas={"galerias_hojas": .85, "defoliacion": .15}, excluye={"cancros"},
  desc="Larvas que forman galerías plateadas en brotes y hojas jóvenes; aumenta en épocas lluviosas.",
  manejo=["Monitorear brotes jóvenes", "Control biológico e insecticidas selectivos en brotación"], fuente="ICA Colombia; Chanchamayo (Dialnet)"),
 dict(id="D11", nombre="Ácaro del tostado de los cítricos (Phyllocoptruta oleivora)", cultivos={C}, cf=.82,
  sintomas={"cicatrices_fruto": .50, "bronceado": .30, "presencia_acaros": .20},
  desc="Bronceado o plateado de la cáscara del fruto y pérdida de calidad externa; presente en mandarina de la costa.",
  manejo=["Monitoreo de frutos y hojas", "Enemigos naturales y acaricidas rotando"], fuente="UNALM - Cañete (Chuchon, 2024)"),
 dict(id="D12", nombre="Mosca de la fruta (Anastrepha fraterculus / Ceratitis capitata)", cultivos={C}, cf=.88,
  sintomas={"picaduras_fruto": .70, "caida_frutos": .30},
  desc="Plaga más importante de los cítricos en varias zonas y plaga cuarentenaria para mercados de destino.",
  manejo=["Control cultural: recoger y enterrar fruta caída, poda sanitaria (puede reducir la población hasta 80%)", "Trampeo y cebos tóxicos; vigilar el índice MTD exigido por SENASA"],
  alerta="Plaga cuarentenaria: coordinar el manejo y reportar al SENASA según el plan del lugar de producción.", fuente="SENASA (2025); SENASA-APHIS cítricos"),
 dict(id="D13", nombre="Fumagina (por mosca blanca / queresas)", cultivos={P, C}, cf=.85,
  sintomas={"fumagina": .50, "insectos_blancos": .50},
  desc="Hongo saprófito que crece sobre mielecilla de insectos chupadores; reduce fotosíntesis y mancha frutos.",
  manejo=["Controlar el insecto, no solo el hollín", "Aceite agrícola y enemigos naturales; insecticidas solo si el nivel lo exige"], fuente="Cáritas/Portal Frutícola (2017); ICA Colombia"),
 dict(id="D14", nombre="Sarna de los cítricos (Elsinoë spp.)", cultivos={C}, cf=.75,
  sintomas={"costras_verrugosas": .60, "manchas_necroticas": .20, "alta_humedad": .20},
  desc="Costras corchosas en frutos y hojas.",
  manejo=["Cúpricos en brotes jóvenes y cuajado", "Poda sanitaria"],
  alerta="Enviar muestra a laboratorio SENASA: Elsinoë australis es plaga cuarentenaria para exportación a EE. UU.", fuente="SENASA (certificación de cítricos)"),
 dict(id="D15", nombre="Sospecha de Huanglongbing (HLB) - plaga cuarentenaria", cultivos={C}, cf=.60,
  sintomas={"moteado_asimetrico": .50, "psilido": .30, "frutos_deformes": .20},
  desc="Enfermedad bacteriana transmitida por el psílido Diaphorina citri. SENASA mantiene vigilancia activa; no se confirma sin laboratorio.",
  manejo=["No mover plantas ni material vegetal del lote", "Marcar el árbol y fotografiar síntomas y psílidos"],
  alerta="🚨 Notificar de inmediato a la oficina de SENASA más cercana. No tratar por cuenta propia.", fuente="SENASA - Plan HLB (informe 2025)"),
]
UMBRAL = 0.35

def diagnosticar(sint, cultivo=None, severidad="Moderada", incidencia=10):
    mem, out = set(sint), []
    for d in DX:
        if cultivo and cultivo not in d["cultivos"]: continue
        pres = {s: p for s, p in d["sintomas"].items() if s in mem}
        match = sum(pres.values())
        if match < UMBRAL: continue
        contra = d.get("excluye", set()) & mem
        cert = d["cf"] * match * 0.5 ** len(contra)
        falta = [SINTOMAS[s] for s in sorted((x for x in d["sintomas"] if x not in mem), key=lambda x: -d["sintomas"][x])[:3]]
        expl = [f"{d['id']}: coincide {match:.0%} del cuadro clínico ({', '.join(SINTOMAS[s] for s in pres)})"]
        if contra: expl.append("⚠️ Contradicen: " + ", ".join(SINTOMAS[s] for s in contra) + " (certeza ÷2 por cada uno)")
        f = {"Leve": .8, "Moderada": 1.0, "Severa": 1.2}[severidad] * (1.1 if incidencia >= 30 else 1.0)
        urg = cert * f
        nivel = "🔴 Alta" if (urg >= .6 or d.get("alerta")) else "🟠 Media" if urg >= .4 else "🟢 Monitoreo"
        out.append(dict(d=d, certeza=round(cert, 2), nivel=nivel, falta=falta, expl=expl))
    return sorted(out, key=lambda r: -r["certeza"])

# ======================= HISTORIAL (SQLite) =======================
DB = "consultas.db"
def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS consultas(fecha TEXT, lote TEXT, cultivo TEXT, etapa TEXT, severidad TEXT, incidencia INT, sintomas TEXT, diagnostico TEXT, certeza REAL)")
    return c
def guardar(ctx, sint, r):
    with db() as c:
        c.execute("INSERT INTO consultas VALUES(?,?,?,?,?,?,?,?,?)", (datetime.now().strftime("%Y-%m-%d %H:%M"), ctx["lote"],
            ctx["cultivo_txt"], ctx["etapa"], ctx["sev"], ctx["inc"], ", ".join(SINTOMAS[s] for s in sint), r["d"]["nombre"], r["certeza"]))

def informe(ctx, sint, res):
    L = ["INFORME DE DIAGNÓSTICO FITOSANITARIO", f"Fecha: {ctx['fecha']} | Lote: {ctx['lote']} | Técnico: {ctx['tecnico']}",
         f"Cultivo: {ctx['cultivo_txt']} {ctx['variedad']} | Etapa: {ctx['etapa']} | Severidad: {ctx['sev']} | Incidencia: {ctx['inc']}%",
         "Síntomas: " + ", ".join(SINTOMAS[s] for s in sint), ""]
    for i, r in enumerate(res, 1):
        d = r["d"]; L += [f"{i}. {d['nombre']} - certeza {r['certeza']:.0%} - prioridad {r['nivel']}", f"   {d['desc']}"]
        if d.get("alerta"): L.append(f"   ALERTA: {d['alerta']}")
        L += [f"   - {m}" for m in d["manejo"]] + [f"   Fuente: {d['fuente']}", ""]
    return "\n".join(L + ["Apoyo a la decisión: validar productos y dosis con un ingeniero agrónomo / etiqueta SENASA."])

# ======================= IA (visión por API de Groq) =======================
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODELOS = [m for m in [os.getenv("GROQ_MODEL"), "qwen/qwen3.8-27b", "qwen/qwen3.6-27b",
                       "meta-llama/llama-4-scout-17b-16e-instruct"] if m]

def _preparar_imagen(img_bytes):
    """Reduce la foto (máx. 1024 px, JPEG) para no pasar el límite de tamaño en base64."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    im.thumbnail((1024, 1024))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()

def extraer_sintomas(img_bytes, media_type=None, api_key=None):
    import requests
    key = api_key or GROQ_API_KEY or os.getenv("GROQ_API_KEY")
    if not key: raise ValueError("Falta la API key de Groq.")
    cat = "\n".join(f"- {k}: {v}" for k, v in SINTOMAS.items())
    prompt = ("Eres fitopatólogo de palta y cítricos. Marca SOLO los síntomas claramente visibles en la foto, "
              f"usando estas claves exactas:\n{cat}\n"
              'Responde SOLO con JSON: {"sintomas": [claves], "observacion": "1-2 frases"}. '
              "Si no hay planta o no se ve claro, sintomas vacío.")
    b64 = _preparar_imagen(img_bytes)
    msg = [{"role": "user", "content": [{"type": "text", "text": prompt},
           {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}]
    ultimo = ""
    for modelo in MODELOS:  # prueba modelos de visión en orden hasta que uno responda
        r = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {key}"}, timeout=60,
                          json={"model": modelo, "messages": msg, "temperature": 0, "max_tokens": 1500})
        if r.status_code == 200:
            txt = re.sub(r"<think>.*?</think>", "", r.json()["choices"][0]["message"]["content"], flags=re.S)
            j = json.loads(re.findall(r"\{.*\}", txt, re.S)[-1])
            return [x for x in j.get("sintomas", []) if x in SINTOMAS], j.get("observacion", "")
        ultimo = f"{modelo}: HTTP {r.status_code} {r.text[:200]}"
        if r.status_code in (401, 403, 429): break  # key inválida o límite: no sirve probar otro modelo
    raise RuntimeError(ultimo)

def analizar_foto():
    st.session_state["ia_error"] = None
    try:
        f = st.session_state["foto"]
        det, obs = extraer_sintomas(f.getvalue(), f.type, st.session_state.get("apikey"))
        for k in SINTOMAS: st.session_state[k] = k in det
        st.session_state["ia_obs"] = obs
    except Exception as e:
        st.session_state["ia_error"] = str(e)

# ======================= INTERFAZ =======================
st.set_page_config(page_title="AgroDiag · Palta & Cítricos", page_icon="🥑", layout="wide")

# Selector de tema
theme = st.sidebar.selectbox("Tema de la aplicación", ["Claro", "Oscuro"])
if theme == "Oscuro":
    st.markdown("""<style>
    .block-container {
        background-color: #121212;
        color: #e0e0e0;
    }
    .hero {
        background: linear-gradient(120deg,#14532d,#3f6212);
        color: #d4d4d4;
        padding: 22px 28px;
        border-radius: 16px;
        margin-bottom: 14px;
    }
    .card {
        background: #1e1e1e;
        border: 1px solid #333;
        border-left: 6px solid var(--c);
        border-radius: 14px;
        padding: 16px 20px;
        margin: 12px 0;
        color: #ccc;
        box-shadow: 0 2px 8px rgba(255,255,255,.1);
    }
    .dx {
        font-size: 1.15rem;
        font-weight: 700;
        color: #a5d6a7;
    }
    .sub {
        color: #aaa;
        font-size: .88rem;
        margin: 4px 0 8px;
    }
    .bar {
        background: #333;
        border-radius: 8px;
        height: 11px;
        overflow: hidden;
    }
    .bar div {
        height: 100%;
    }
    .badge {
        float: right;
        font-size: .8rem;
        font-weight: 600;
        background: #333;
        border-radius: 12px;
        padding: 2px 10px;
        color: #a5d6a7;
        border: 1px solid #a5d6a7;
    }
    </style>""", unsafe_allow_html=True)
else:
    # Para tema claro solo dejamos el CSS original
    st.markdown("""<style>
    .block-container{padding-top:1.2rem;max-width:1150px}
    .hero{background:linear-gradient(120deg,#14532d,#3f6212);color:#fff;padding:22px 28px;border-radius:16px;margin-bottom:14px}
    .hero h1{margin:0;font-size:1.8rem;color:#fff}.hero p{margin:4px 0 0;opacity:.9}
    .card{background:#fff;border:1px solid #e5e7eb;border-left:6px solid var(--c);border-radius:14px;padding:16px 20px;margin:12px 0;color:#111;box-shadow:0 2px 8px rgba(0,0,0,.06)}
    .dx{font-size:1.15rem;font-weight:700}.sub{color:#555;font-size:.88rem;margin:4px 0 8px}
    .bar{background:#e5e7eb;border-radius:8px;height:11px;overflow:hidden}.bar div{height:100%}
    .badge{float:right;font-size:.8rem;font-weight:600;background:#f3f4f6;border-radius:12px;padding:2px 10px}
    </style>""", unsafe_allow_html=True)

st.markdown("""<div class="hero"><h1>🥑 AgroDiag · Palta &amp; Cítricos</h1>
<p>Sistema experto de diagnóstico fitosanitario · Huacho / costa central · UNJFSC</p></div>""", unsafe_allow_html=True)

with st.sidebar:
    st.header("📋 Datos de la consulta")
    ctx = dict(lote=st.text_input("Lote / fundo", "Lote 1"), tecnico=st.text_input("Técnico"), fecha=str(date.today()))
    cult = st.radio("Cultivo", ["Palta", "Cítricos", "No sé"], horizontal=True)
    ctx["cultivo"] = {"Palta": P, "Cítricos": C, "No sé": None}[cult]; ctx["cultivo_txt"] = cult
    ctx["variedad"] = st.text_input("Variedad", "Hass" if cult == "Palta" else "")
    ctx["etapa"] = st.selectbox("Etapa fenológica", ["Brotación", "Floración", "Cuajado", "Crecimiento de fruto", "Cosecha", "Poscosecha"])
    ctx["sev"] = st.select_slider("Severidad del daño", ["Leve", "Moderada", "Severa"], "Moderada")
    ctx["inc"] = st.slider("Incidencia (% de plantas afectadas)", 0, 100, 10)
    st.caption("Apoyo a la decisión. Validar productos y dosis con un ingeniero agrónomo.")

CASOS = {"Tristeza del palto": ["raices_podridas", "marchitez", "clorosis", "mal_drenaje"], "Antracnosis": ["manchas_necroticas", "pudricion_pedunculo", "alta_humedad"],
         "Arañita roja": ["bronceado", "presencia_acaros", "defoliacion"], "Mosca de la fruta": ["picaduras_fruto", "caida_frutos"]}
def caso(n):
    for k in SINTOMAS: st.session_state[k] = k in CASOS[n]
def limpiar():
    for k in SINTOMAS: st.session_state[k] = False

t1, t2, t3, t4 = st.tabs(["🔍 Diagnóstico", "📷 Foto (IA)", "📚 Fichas técnicas", "🗂️ Historial"])

with t1:
    c = st.columns(5); c[0].markdown("**Ejemplos:**")
    for col, n in zip(c[1:], CASOS): col.button(n, on_click=caso, args=(n,), width="stretch")
    st.button("🧹 Limpiar síntomas", on_click=limpiar)
    cols = st.columns(2)
    for i, (g, items) in enumerate(GRUPOS.items()):
        with cols[i % 2].container(border=True):
            st.markdown(f"**{g}**")
            for k, v in items.items(): st.checkbox(v, key=k)
    sint = [k for k in SINTOMAS if st.session_state.get(k)]
    m = st.columns(3); m[0].metric("Síntomas", len(sint)); m[1].metric("Severidad", ctx["sev"]); m[2].metric("Incidencia", f"{ctx['inc']}%")
    if st.button("🔎 Diagnosticar", type="primary", width="stretch"):
        st.session_state["res"] = (diagnosticar(sint, ctx["cultivo"], ctx["sev"], ctx["inc"]), list(sint))
    if "res" in st.session_state:
        res, ssint = st.session_state["res"]
        if not res: st.warning("Información insuficiente: agrega síntomas más específicos.")
        for i, r in enumerate(res):
            d, p = r["d"], int(r["certeza"] * 100)
            col = "#16a34a" if p >= 70 else "#f59e0b" if p >= 45 else "#ef4444"
            st.markdown(f'<div class="card" style="--c:{col}"><span class="badge">Prioridad: {r["nivel"]}</span><div class="dx">{d["nombre"]}</div>'
                        f'<div class="sub">{d["desc"]}</div><div class="bar"><div style="width:{p}%;background:{col}"></div></div>'
                        f'<div class="sub">Certeza {p}%</div></div>', unsafe_allow_html=True)
            if d.get("alerta"): st.error(d["alerta"])
            with st.expander("💊 Manejo recomendado", expanded=(i == 0)):
                for x in d["manejo"]: st.markdown(f"- {x}")
                if r["falta"]: st.info("🔎 Para confirmar, revisa: " + ", ".join(r["falta"]))
            with st.expander("🧠 ¿Por qué este diagnóstico? · fuentes"):
                for e in r["expl"]: st.markdown(f"- {e}")
                st.caption("Fuentes: " + d["fuente"])
        if res:
            a, b = st.columns(2)
            if a.button("💾 Guardar en historial", width="stretch"): guardar(ctx, ssint, res[0]); st.success("Guardado")
            b.download_button("📄 Descargar informe", informe(ctx, ssint, res), f"informe_{ctx['lote']}.txt", width="stretch")

with t2:
    st.markdown("### Diagnóstico por foto: IA propone síntomas, el sistema experto decide")
    # Se eliminó la entrada para API key opcional
    st.file_uploader("Foto de hoja, fruto o tronco", type=["jpg", "jpeg", "png", "webp"], key="foto")
    if st.session_state.get("foto"):
        st.image(st.session_state["foto"], width=320)
        st.button("🤖 Analizar con IA", type="primary", on_click=analizar_foto)
    if st.session_state.get("ia_error"): st.error(f"No se pudo analizar: {st.session_state['ia_error']}")
    if st.session_state.get("ia_obs"): st.success(f"👁️ La IA observa: {st.session_state['ia_obs']}\n\nLos síntomas se marcaron en la pestaña Diagnóstico: revísalos y pulsa Diagnosticar.")

with t3:
    sel = st.selectbox("Enfermedad o plaga", [d["nombre"] for d in DX]); d = next(x for x in DX if x["nombre"] == sel)
    st.markdown(f"**Cultivo:** {', '.join('Palta' if x == P else 'Cítricos' for x in sorted(d['cultivos']))}  \n{d['desc']}")
    if d.get("alerta"): st.error(d["alerta"])
    st.markdown("**Síntomas y peso en el diagnóstico**")
    st.dataframe(pd.DataFrame([{"Síntoma": SINTOMAS[k], "Peso": f"{v:.0%}"} for k, v in d["sintomas"].items()]), hide_index=True, width="stretch")
    st.markdown("**Manejo**")
    for x in d["manejo"]:
        st.markdown(f"- {x}")
    st.caption("Fuentes: " + d["fuente"])

with t4:
    try:
        df = pd.read_sql("SELECT * FROM consultas ORDER BY fecha DESC", db())
        st.dataframe(df, hide_index=True, width="stretch")
        if len(df): st.download_button("⬇️ Exportar CSV", df.to_csv(index=False), "historial.csv")
    except Exception as e: st.info(f"Sin historial aún. {e}")
