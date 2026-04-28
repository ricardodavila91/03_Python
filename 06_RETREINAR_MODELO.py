#!/usr/bin/env python3
"""
RETREINAMENTO CONTÍNUO DO MODELO DE FRAUDE
Grupo Atem | DARC | Auditoria Interna

Fluxo:
  1. Lê base histórica rotulada (CSV cumulativo de todas as auditorias).
  2. Treina um modelo "challenger" com os dados atualizados.
  3. Compara com o modelo "champion" em vigor.
  4. Promove o challenger SOMENTE se melhorar ROC-AUC >= 1 pp.
  5. Versiona o modelo (arquivo com timestamp) e registra métricas.
  6. Detecta data drift (aviso, não bloqueia).

Estrutura criada em 10_Claude/ml_fraude/:
  base_historico.csv              (você mantém atualizado)
  modelo_atual.pkl                (champion em produção)
  versoes/modelo_YYYYMMDD_HHMM.pkl (histórico de challengers)
  log_retreinamentos.csv          (métricas por execução)
  README.md                       (instruções)

Uso:
  python 14_RETREINAR_MODELO.py
"""

import pickle
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler

# ============================================================
# Configuração
# ============================================================
BASE_DIR = Path(
    r"C:\Users\ricardo.oliveira\OneDrive - ATEM'S DISTRIBUIDORA DE PETROLEO S.A"
    r"\10_Claude\ml_fraude"
)
BASE_HIST = BASE_DIR / "base_historico.csv"
MODELO_ATUAL = BASE_DIR / "modelo_atual.pkl"
VERSOES_DIR = BASE_DIR / "versoes"
LOG_RETREINO = BASE_DIR / "log_retreinamentos.csv"
README = BASE_DIR / "README.md"

# Regras de promoção
GANHO_MINIMO_ROC_AUC = 0.01          # 1 pp
MIN_LINHAS_TREINO = 30                # abaixo disso o treino é ruído
MIN_FRAUDES = 5                       # abaixo disso a classe minoritária é rala demais
DRIFT_SIGMA = 2.0                     # aviso se média mover >2σ vs versão anterior


# ============================================================
# Setup inicial
# ============================================================
def garantir_estrutura() -> bool:
    """Cria pastas e o CSV template se não existirem. Retorna True se pronto para treinar."""
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    VERSOES_DIR.mkdir(parents=True, exist_ok=True)

    if not README.exists():
        README.write_text(_readme_texto(), encoding="utf-8")

    if not BASE_HIST.exists():
        template = pd.DataFrame(columns=[
            "numero_nf", "data_compra", "fornecedor", "valor_total", "quantidade",
            "preco_unitario", "benchmark_platts", "criado_por", "aprovado_por",
            "data_pagamento", "fraude_confirmada", "origem_auditoria", "observacao",
        ])
        template.to_csv(BASE_HIST, index=False, encoding="utf-8-sig")
        print(f"📄 Criado template em: {BASE_HIST}")
        print("   Preencha com achados rotulados (fraude_confirmada = 0 ou 1) e rode de novo.")
        return False

    return True


def _readme_texto() -> str:
    return (
        "# ml_fraude/ — Pipeline de retreino do modelo de fraude\n\n"
        "## Arquivos\n\n"
        "- `base_historico.csv` — todos os achados de auditorias já encerradas, rotulados.\n"
        "  Colunas obrigatórias: `numero_nf, data_compra, fornecedor, valor_total, quantidade, `\n"
        "  `preco_unitario, benchmark_platts, criado_por, aprovado_por, data_pagamento, fraude_confirmada`.\n"
        "  `fraude_confirmada`: 1 = fraude confirmada após investigação, 0 = caso legítimo (falso positivo\n"
        "  ou controle que passou no teste).\n\n"
        "- `modelo_atual.pkl` — modelo champion em produção, consumido pelo 12_MASTER_AUDITORIA_MENSAL.py.\n\n"
        "- `versoes/` — arquivamento de cada modelo treinado (challenger), com timestamp no nome.\n\n"
        "- `log_retreinamentos.csv` — uma linha por execução com métricas (para ver drift ao longo do tempo).\n\n"
        "## Como rotular um achado\n\n"
        "Depois que o auditor encerrar um achado na planilha Gestao_Auditorias_Internas.xlsx,\n"
        "acrescente 1 linha neste CSV com o resultado final:\n\n"
        "- `fraude_confirmada=1` se a apuração confirmou fraude/desvio intencional.\n"
        "- `fraude_confirmada=0` se foi falso positivo ou divergência legítima (hedge, urgência, etc).\n\n"
        "## Quando rodar o retreino\n\n"
        "Mensalmente ou após cada auditoria encerrada com >=10 achados novos rotulados.\n"
        "Executar: `python 14_RETREINAR_MODELO.py`\n"
    )


# ============================================================
# Engenharia de features (espelha 13_TREINAR_MODELO_FRAUDE.py)
# ============================================================
FEATURE_COLS = [
    "log_valor",
    "desvio_preco_fornecedor_%",
    "qtd_anormal",
    "compras_usuario_mes",
    "sod_violation",
    "valor_repetido",
    "fornecedor_encoded",
    "criado_por_encoded",
]


def engenharia_features(df: pd.DataFrame, label_encoders: dict | None = None):
    """Gera as mesmas features usadas pelo modelo champion (13_). Retorna (df_final, encoders)."""
    df = df.copy()
    df["data_compra"] = pd.to_datetime(df["data_compra"], errors="coerce")

    df["log_valor"] = np.log1p(df["valor_total"].fillna(0))

    media_forn = df.groupby("fornecedor")["preco_unitario"].transform("mean")
    df["desvio_preco_fornecedor_%"] = (
        (df["preco_unitario"] / media_forn - 1).abs() * 100
    ).fillna(0)

    media_qtd = df.groupby("fornecedor")["quantidade"].transform("mean")
    df["qtd_anormal"] = ((df["quantidade"] / media_qtd) > 2).fillna(False).astype(int)

    df["ano_mes"] = df["data_compra"].dt.to_period("M")
    df["compras_usuario_mes"] = df.groupby(["criado_por", "ano_mes"])["numero_nf"].transform("count")

    df["sod_violation"] = (df["criado_por"] == df["aprovado_por"]).astype(int)

    freq = df["valor_total"].value_counts()
    df["valor_repetido"] = df["valor_total"].isin(freq[freq > 2].index).astype(int)

    encoders = label_encoders or {}
    for col in ("fornecedor", "criado_por"):
        if col in encoders:
            known = set(encoders[col].classes_)
            df[f"{col}_encoded"] = df[col].astype(str).apply(
                lambda v: encoders[col].transform([v])[0] if v in known else -1
            )
        else:
            le = LabelEncoder()
            df[f"{col}_encoded"] = le.fit_transform(df[col].astype(str))
            encoders[col] = le

    return df[FEATURE_COLS + ["fraude_confirmada"]].fillna(0), encoders


# ============================================================
# Validação dos dados
# ============================================================
def validar_base(df: pd.DataFrame) -> list[str]:
    problemas = []
    obrig = {"numero_nf", "data_compra", "fornecedor", "valor_total", "quantidade",
             "preco_unitario", "criado_por", "aprovado_por", "fraude_confirmada"}
    faltando = obrig - set(df.columns)
    if faltando:
        problemas.append(f"Colunas faltando: {sorted(faltando)}")
    if len(df) < MIN_LINHAS_TREINO:
        problemas.append(f"Base tem {len(df)} linhas — mínimo {MIN_LINHAS_TREINO}.")
    if "fraude_confirmada" in df.columns:
        n_fraudes = int(df["fraude_confirmada"].sum())
        if n_fraudes < MIN_FRAUDES:
            problemas.append(f"Só {n_fraudes} fraudes rotuladas — mínimo {MIN_FRAUDES}.")
        if df["fraude_confirmada"].isin([0, 1]).sum() != len(df):
            problemas.append("fraude_confirmada precisa ser só 0 ou 1.")
    return problemas


# ============================================================
# Treino
# ============================================================
def treinar(df_feat: pd.DataFrame) -> dict:
    X = df_feat[FEATURE_COLS]
    y = df_feat["fraude_confirmada"].astype(int)

    scaler = StandardScaler()
    X_scaled = pd.DataFrame(scaler.fit_transform(X), columns=FEATURE_COLS)

    X_tr, X_te, y_tr, y_te = train_test_split(
        X_scaled, y, test_size=0.2, random_state=42, stratify=y
    )

    modelo = RandomForestClassifier(
        n_estimators=100, max_depth=10, min_samples_split=5, min_samples_leaf=2,
        random_state=42, n_jobs=-1, class_weight="balanced",
    )
    modelo.fit(X_tr, y_tr)

    y_pred = modelo.predict(X_te)
    y_proba = modelo.predict_proba(X_te)[:, 1]

    cv = cross_val_score(modelo, X_scaled, y, cv=5, scoring="roc_auc")

    metricas = {
        "n_linhas": len(df_feat),
        "n_fraudes": int(y.sum()),
        "accuracy": float((y_pred == y_te).mean()),
        "precision": float(((y_pred == 1) & (y_te == 1)).sum() / max((y_pred == 1).sum(), 1)),
        "recall": float(((y_pred == 1) & (y_te == 1)).sum() / max((y_te == 1).sum(), 1)),
        "roc_auc": float(roc_auc_score(y_te, y_proba)),
        "cv_mean": float(cv.mean()),
        "cv_std": float(cv.std()),
    }
    return {"modelo": modelo, "scaler": scaler, "metricas": metricas}


# ============================================================
# Comparação champion × challenger e promoção
# ============================================================
def carregar_champion() -> dict | None:
    if not MODELO_ATUAL.exists():
        return None
    with open(MODELO_ATUAL, "rb") as f:
        return pickle.load(f)


def decidir_promocao(champion: dict | None, challenger_met: dict) -> tuple[bool, str]:
    if champion is None:
        return True, "Não há champion — challenger promovido como baseline."

    champ_auc = champion.get("metricas", {}).get("roc_auc", 0.0)
    chal_auc = challenger_met["roc_auc"]
    ganho = chal_auc - champ_auc

    if ganho >= GANHO_MINIMO_ROC_AUC:
        return True, f"Challenger ganhou +{ganho*100:.1f} pp ROC-AUC vs champion ({chal_auc:.3f} vs {champ_auc:.3f})."
    return False, f"Challenger não supera champion em {GANHO_MINIMO_ROC_AUC*100:.0f} pp (ganho {ganho*100:+.1f} pp). Mantendo champion."


# ============================================================
# Detecção simples de drift
# ============================================================
def detectar_drift(df_feat: pd.DataFrame, champion: dict | None) -> list[str]:
    if champion is None or "features_stats" not in champion:
        return []
    avisos = []
    stats_ant = champion["features_stats"]
    for col in FEATURE_COLS:
        if col not in stats_ant:
            continue
        mu_ant, sd_ant = stats_ant[col]
        if sd_ant == 0:
            continue
        mu_new = float(df_feat[col].mean())
        z = abs(mu_new - mu_ant) / sd_ant
        if z > DRIFT_SIGMA:
            avisos.append(f"  ⚠️ {col}: média shiftou {z:.1f}σ (antes {mu_ant:.2f} → agora {mu_new:.2f})")
    return avisos


# ============================================================
# Persistência
# ============================================================
def salvar_modelo(pacote: dict, promover: bool) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    arquivo_versao = VERSOES_DIR / f"modelo_{stamp}.pkl"
    with open(arquivo_versao, "wb") as f:
        pickle.dump(pacote, f)

    if promover:
        with open(MODELO_ATUAL, "wb") as f:
            pickle.dump(pacote, f)

    return arquivo_versao


def registrar_log(met: dict, promovido: bool, motivo: str):
    linha = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        **met,
        "promovido": promovido,
        "motivo": motivo,
    }
    df_linha = pd.DataFrame([linha])
    if LOG_RETREINO.exists():
        df_linha.to_csv(LOG_RETREINO, mode="a", header=False, index=False, encoding="utf-8-sig")
    else:
        df_linha.to_csv(LOG_RETREINO, index=False, encoding="utf-8-sig")


# ============================================================
# Orquestrador
# ============================================================
def main():
    print("=" * 80)
    print("RETREINAMENTO CONTÍNUO — MODELO DE FRAUDE")
    print(f"Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print("=" * 80)

    if not garantir_estrutura():
        return 0

    # [1/5] carregar
    df = pd.read_csv(BASE_HIST, encoding="utf-8-sig")
    print(f"\n[1/5] Base histórica: {len(df)} linha(s)")

    problemas = validar_base(df)
    if problemas:
        print("\n❌ Base não passou na validação:")
        for p in problemas:
            print("   •", p)
        print("\nCorrija os itens acima e rode de novo.")
        return 1

    # [2/5] features
    print("\n[2/5] Engenharia de features…")
    df_feat, encoders = engenharia_features(df)
    print(f"   Features: {FEATURE_COLS}")

    # [3/5] treinar challenger
    print("\n[3/5] Treinando challenger…")
    resultado = treinar(df_feat)
    met = resultado["metricas"]
    print(f"   n={met['n_linhas']}  fraudes={met['n_fraudes']}")
    print(f"   ROC-AUC={met['roc_auc']:.3f}  CV={met['cv_mean']:.3f}±{met['cv_std']:.3f}")
    print(f"   precision={met['precision']:.2%}  recall={met['recall']:.2%}")

    # [4/5] comparar e decidir
    champion = carregar_champion()
    print("\n[4/5] Comparação champion × challenger")
    if champion is None:
        print("   (sem champion ainda)")
    else:
        cm = champion.get("metricas", {})
        print(f"   champion:   ROC-AUC={cm.get('roc_auc', 0):.3f}  n={cm.get('n_linhas', '?')}")
        print(f"   challenger: ROC-AUC={met['roc_auc']:.3f}  n={met['n_linhas']}")

    avisos_drift = detectar_drift(df_feat, champion)
    if avisos_drift:
        print("\n   ⚠️ Data drift detectado:")
        for a in avisos_drift:
            print(a)

    promover, motivo = decidir_promocao(champion, met)
    print(f"\n   Decisão: {'🟢 PROMOVER' if promover else '🔴 MANTER champion'}")
    print(f"   Motivo: {motivo}")

    # [5/5] salvar + log
    pacote = {
        "modelo": resultado["modelo"],
        "scaler": resultado["scaler"],
        "label_encoders": encoders,
        "feature_names": FEATURE_COLS,
        "metricas": met,
        "features_stats": {c: (float(df_feat[c].mean()), float(df_feat[c].std(ddof=0)))
                           for c in FEATURE_COLS},
        "data_treinamento": datetime.now().isoformat(timespec="seconds"),
    }
    arquivo = salvar_modelo(pacote, promover)
    registrar_log(met, promover, motivo)

    print(f"\n[5/5] Versão arquivada: {arquivo.name}")
    if promover:
        print(f"       Champion atualizado: {MODELO_ATUAL.name}")
    print(f"       Log: {LOG_RETREINO.name}")
    print("\n" + "=" * 80)
    print("✅ RETREINAMENTO CONCLUÍDO")
    print("=" * 80)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
